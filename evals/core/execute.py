"""Backend-neutral run: materialize, subject, deterministic checks, judge, artifacts.

Status mapping is fixed: ``success`` (all stages completed, every check passed),
``failed`` (stages completed, a check failed), ``timeout`` (a command exceeded
its timeout), ``error`` (malformed JSON, missing model, unsupported variant,
provider quota, isolation refusal or an invalid judge scorecard). Terminal
artifacts are written for every outcome, including failures that happen before
the sandbox exists.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from . import artifacts as artifacts_api
from .backend_api import RunRequest
from .checks import (CommandError, collect_usage, empty_usage, parse_opencode, quota_hold, run_checks,
                     run_isolated, run_process, timeout_seconds)
from .judge import judge_workspace
from .knowledge import sanitize
from .profiles import load_profile, resolve_fallback
from .sandbox import IsolationError, materialize, opencode_command, safe_path

ARTIFACTS = artifacts_api.ARTIFACTS
_TIMEOUTS = {'subject': 900.0, 'check': 300.0, 'judge': 600.0}
# Identity recorded when the caller is the shared core rather than a repository
# backend; a backend passes its own name/version/ids to execute_experiment.
CORE_BACKEND = {'name': 'core', 'version': '1', 'ids': {}}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def _elapsed(started: float) -> int:
    return round((time.monotonic() - started) * 1000)


def _record(attempts: list[dict], action: str, result: str, duration_ms: int) -> None:
    attempts.append({'action': action, 'result': result, 'duration_ms': duration_ms, 'incident': None})


def _relative_files(root: Path) -> list[str]:
    found = []
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or '.git' in path.parts or not path.is_file():
            continue
        found.append(path.relative_to(root).as_posix())
    return found


def build_patch(baseline: Path, workspace: Path) -> str:
    """Deterministic unified diff of the sandbox against its materialized base."""
    lines = []
    for relative in sorted(set(_relative_files(baseline)) | set(_relative_files(workspace))):
        original, result = baseline / relative, workspace / relative
        old = original.read_bytes() if original.is_file() else b''
        new = result.read_bytes() if result.is_file() else b''
        if old == new:
            continue
        lines.append(f'diff --git a/{relative} b/{relative}\n')
        if b'\0' in old or b'\0' in new:
            lines.append(f'Binary files a/{relative} and b/{relative} differ\n')
            continue
        lines.extend(difflib.unified_diff(old.decode('utf-8', 'replace').splitlines(keepends=True),
                                          new.decode('utf-8', 'replace').splitlines(keepends=True),
                                          f'a/{relative}', f'b/{relative}'))
    text = ''.join(lines)
    return text if text.endswith('\n') or not text else text + '\n'


# Directories that belong to the harness or the toolchain, never to the code an
# experiment produced: the materialized instructions and skills, the checkout
# metadata and every tool cache. Counted code is the deliverable, not the input.
_SKIP_DIRECTORIES = {'.git', '.opencode', '.cursor', '__pycache__', '.venv', 'venv',
                     '.mypy_cache', '.pytest_cache', '.ruff_cache'}


def code_metrics(workspace: Path, patch: str) -> dict:
    """How much code the run left behind, and how much of it the patch moved.

    The workspace is counted after the subject and before the checks, exactly like
    the patch: a check's own scratch files are not the experiment's deliverable.
    """
    modules = lines = 0
    for path in sorted(workspace.rglob('*.py')):
        relative = path.relative_to(workspace)
        if path.is_symlink() or not path.is_file():
            continue
        if any(part in _SKIP_DIRECTORIES for part in relative.parts):
            continue
        modules += 1
        lines += len(path.read_text(encoding='utf-8', errors='replace').splitlines())
    added = removed = changed = 0
    for line in patch.splitlines():
        if line.startswith('diff --git '):
            changed += line.rpartition(' b/')[-1].endswith('.py')
        elif line.startswith(('+++', '---')):
            continue
        elif line.startswith('+'):
            added += 1
        elif line.startswith('-'):
            removed += 1
    return {'workspace': {'python_modules': modules, 'python_lines': lines},
            'patch': {'lines_added': added, 'lines_removed': removed, 'python_modules': changed}}


def _role_totals(roles: list[dict]) -> dict:
    """Provider usage and time summed over the roles that actually ran."""
    totals = empty_usage()
    totals['duration_ms'] = sum(role['duration_ms'] for role in roles)
    for role in roles:
        collect_usage(totals, role)
    return totals


def _task_file(repo_root: Path, task_id: str) -> dict:
    data = json.loads((repo_root / 'evals/tasks' / task_id / 'task.json').read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('Task manifest must be a JSON object')
    return data


def _rubric(repo_root: Path, task: dict) -> dict | list:
    if 'rubric' in task:
        value = task['rubric']
    elif task.get('rubric_file'):
        value = json.loads(safe_path(repo_root, task['rubric_file']).read_text(encoding='utf-8'))
    else:
        raise ValueError('Task manifest must define a rubric or rubric_file')
    if not isinstance(value, (dict, list)) or not value:
        raise ValueError('Rubric must be a nonempty object or list')
    return value


def _prompt(repo_root: Path, task: dict) -> str:
    if isinstance(task.get('prompt'), str) and task['prompt'].strip():
        return task['prompt']
    if task.get('prompt_file'):
        return safe_path(repo_root, task['prompt_file']).read_text(encoding='utf-8')
    raise ValueError('Task manifest must define a prompt or prompt_file')


def _timeout(task: dict, stage: str) -> float:
    return timeout_seconds(task.get(f'{stage}_timeout_seconds'), _TIMEOUTS[stage])


def _fallback_report(status: str, error: str | None, checks: list[dict]) -> str:
    lines = ['# Evaluation report', '', f'Status: {status}', '']
    if error:
        lines.extend([f'Error: `{error}`', ''])
    if checks:
        lines.extend(['## Deterministic checks', ''])
        lines.extend(f"- {check['id']}: {check['status']}" for check in checks)
    return '\n'.join(lines) + '\n'


def _base_manifest(request: RunRequest, backend: dict | None = None) -> dict:
    return {
        'schema_version': '1',
        'backend': dict(backend or CORE_BACKEND),
        'run_id': request.run_id,
        'task': {'id': request.task_id, 'hash': '', 'rubric_hash': ''},
        'include_numbers': list(request.include),
        'exclude_numbers': list(request.exclude),
        'harness_ids': list(request.selection.harness_ids),
        'source_commit': request.source_commit,
        'catalog_version': '',
        'harness_hashes': {},
        'knowledge_revision': request.knowledge_revision,
        'subject_profile': {}, 'judge_profile': {},
        'model': {'provider': '', 'model': '', 'variant': None},
        'opencode_version': '',
        'attempts': [], 'checks': [], 'metrics': {}, 'judge_score': None,
        'artifacts': dict(ARTIFACTS), 'status': 'error',
        'started_at': '', 'finished_at': '',
    }


def _catalog_version(repo_root: Path) -> str:
    try:
        return (repo_root / 'VERSION').read_text(encoding='utf-8').strip()
    except OSError:
        return ''


def _rule_pair_sources(repo_root: Path, identifier: str) -> list[tuple[str, Path]]:
    """Sources of a rule ID that has no directory of its own.

    Rules live under their owning layer directory — `rules/<owner>/context/<id>.mdc`
    and `rules/<owner>/review/<id>.md` — so an ID named after a directory it does not
    have is still recorded by its pair.
    """
    found = []
    for part in ('context', 'review'):
        for path in sorted((repo_root / 'harnesses' / 'rules').glob(f'*/{part}/{identifier}.*')):
            found.append((str(path.relative_to(repo_root)), path))
    return found


def _harness_hashes(repo_root: Path, harness_ids: tuple[str, ...]) -> dict:
    hashes = {}
    for identifier in harness_ids:
        digest = hashlib.sha256()
        sources = [
            (f'{band}/{relative}', directory / relative)
            for band in ('rules', 'skills', 'hooks', 'agents')
            if (directory := repo_root / 'harnesses' / band / identifier).is_dir()
            for relative in _relative_files(directory)
        ]
        sources = sources or _rule_pair_sources(repo_root, identifier)
        if not sources:
            continue
        for name, path in sources:
            digest.update(name.encode('utf-8') + b'\0')
            digest.update(path.read_bytes())
        hashes[identifier] = digest.hexdigest()
    return hashes


def _failure_kind(failure: Exception, default: str = 'invalid_task') -> str:
    if isinstance(failure, CommandError):
        return failure.kind
    return 'isolation_error' if isinstance(failure, IsolationError) else default


def _quota_diagnostic(artifact_dir: Path, manifest: dict, stage: str, alias: str,
                      failure: Exception, profile: dict | None = None) -> str:
    """Record an exhausted provider as its own artifact and return the plain reason.

    The provider sentence and the moment it states are what a reader needs: the
    raw payload is the artifact, and the run's report carries one readable line.
    """
    details = quota_hold(str(failure))
    profile = profile or manifest.get(f'{alias}_profile') or {}
    artifacts_api.write_diagnostic(
        artifact_dir, artifacts_api.DIAGNOSTICS['provider_quota'],
        json.dumps(sanitize({'run_id': manifest.get('run_id', ''), 'stage': stage, 'role': alias,
                             'observed_at': _now(), 'provider': profile.get('provider', ''),
                             'model': profile.get('model', ''), 'provider_said': details['message'],
                             'reset_hint': details['hint'], 'reset_at': details['reset_at'],
                             'reset_timezone': details['reset_timezone']}),
                   ensure_ascii=False, indent=2) + '\n')
    reason = details['message']
    if details['reset_at']:
        reason += f" (resets at {details['reset_at']}, {details['reset_timezone']} timezone)"
    elif details['hint']:
        reason += f" (reset stated as {details['hint']})"
    else:
        reason += ' (no reset time stated)'
    return reason


def _subject(request: RunRequest, task: dict, profile: dict, prompt: str, workspace: Path) -> tuple[str, dict]:
    timeout = _timeout(task, 'subject')
    if request.subject_command:
        # Test/transport override: a launcher, never a second model choice.
        result = run_process([*request.subject_command, *opencode_command(profile, prompt)],
                             cwd=workspace, timeout=timeout)
    else:
        result = run_isolated(opencode_command(profile, prompt), workspace, timeout=timeout, role='subject')
    return parse_opencode(result)


def _judge(request: RunRequest, task: dict, profile: dict, workspace: Path, rubric: dict | list,
           checks: list[dict], artifact_dir: Path) -> tuple[dict, str, dict]:
    return judge_workspace(workspace, profile, rubric, checks, command=request.judge_command,
                           timeout=_timeout(task, 'judge'), diagnostics=artifact_dir)


def _fallback_note(alias: str, primary: str, reason: str) -> str:
    return (f'> Judged by the fallback profile `{alias}`: the primary judge `{primary}` '
            f'answered: {reason}\n\n')


def _judge_outcome(request: RunRequest, task: dict, profile: dict, workspace: Path, rubric: dict | list,
                   checks: list[dict], artifact_dir: Path, manifest: dict) -> dict:
    """Judge the workspace, and after a provider quota the declared fallback judge.

    Only the provider-quota symptom falls back: a closed window is a provider
    state that another fixed profile can answer, while a timeout, a broken
    command or a refused scorecard is a defect no substitution would fix.
    """
    try:
        scorecard, report, metrics = _judge(request, task, profile, workspace, rubric, checks, artifact_dir)
        return {'scorecard': scorecard, 'report': report, 'metrics': metrics}
    except (CommandError, IsolationError, OSError, ValueError) as failure:
        kind = _failure_kind(failure, 'isolation_error')
        if kind != 'provider_quota':
            return {'failure': failure, 'kind': kind, 'detail': str(failure)}
        detail = _quota_diagnostic(artifact_dir, manifest, 'judge', 'judge', failure, profile=profile)
        alias, fallback, problem = resolve_fallback(request.repo_root, profile, request.judge_profile)
        if fallback is None:
            if problem:
                detail = f'{detail}; {problem}'
            return {'failure': failure, 'kind': kind, 'detail': detail}
        try:
            scorecard, report, metrics = _judge(request, task, fallback, workspace, rubric, checks, artifact_dir)
        except (CommandError, IsolationError, OSError, ValueError) as second:
            second_kind = _failure_kind(second, 'isolation_error')
            second_detail = (_quota_diagnostic(artifact_dir, manifest, 'judge', 'judge', second,
                                               profile=fallback)
                             if second_kind == 'provider_quota' else str(second))
            return {'failure': second, 'kind': second_kind, 'fallback': alias,
                    'detail': f'{detail}; the fallback {alias!r} failed as well: {second_detail}'}
        return {'scorecard': scorecard, 'report': report, 'metrics': metrics, 'fallback': alias,
                'fallback_profile': fallback, 'kind': kind, 'detail': detail}


def _capture_patch(request: RunRequest, workspace: Path) -> str:
    try:
        return build_patch(Path(request.workdir) / 'baseline', workspace)
    except (OSError, ValueError):
        return ''


def execute_experiment(request: RunRequest, artifact_dir: Path, *, backend: dict | None = None) -> dict:
    """Run one experiment and always write terminal artifacts before returning.

    ``backend`` is the producing adapter's identity — ``{'name', 'version',
    'ids'}`` — recorded in the manifest so a comparison can attribute runs to a
    backend. It defaults to the shared core identity.
    """
    artifact_dir = Path(artifact_dir)
    manifest = _base_manifest(request, backend)
    manifest['started_at'] = _now()
    attempts, checks = manifest['attempts'], manifest['checks']
    metrics: dict = {}
    report, patch, scorecard = '', '', None
    captured = False
    status, error = 'error', None
    workspace = None
    stage, stage_started = 'task', time.monotonic()
    try:
        task = _task_file(request.repo_root, request.task_id)
        rubric = _rubric(request.repo_root, task)
        prompt = _prompt(request.repo_root, task)
        manifest['task'] = {'id': str(task.get('id', request.task_id)),
                            'hash': _digest(_canonical(task)),
                            'rubric_hash': _digest(_canonical(rubric))}
        manifest['catalog_version'] = _catalog_version(request.repo_root)
        manifest['harness_hashes'] = _harness_hashes(request.repo_root, request.selection.harness_ids)
        subject_profile = load_profile(request.repo_root, request.subject_profile, role='subject')
        judge_profile = load_profile(request.repo_root, request.judge_profile, role='judge')
        manifest['subject_profile'], manifest['judge_profile'] = subject_profile, judge_profile
        manifest['model'] = {'provider': subject_profile['provider'], 'model': subject_profile['model'],
                             'variant': subject_profile['variant']}
        manifest['opencode_version'] = subject_profile['opencode_version']

        stage, stage_started = 'materialize', time.monotonic()
        workspace = materialize(request.repo_root, task, request.selection, Path(request.workdir))
        _record(attempts, 'materialize', 'ok', _elapsed(stage_started))

        # Probe self-check: declared on_fixture expectations must hold on the
        # pristine fixture, before any model spends tokens on a broken probe.
        stage, stage_started = 'fixture_checks', time.monotonic()
        declared = [entry for entry in task.get('checks', [])
                    if isinstance(entry, dict) and entry.get('on_fixture')]
        outcomes = run_checks(declared, workspace, default_timeout=_timeout(task, 'check')) if declared else []
        violated = [f"{entry.get('id', 'check')} expected on_fixture={entry['on_fixture']}, got {outcome['status']}"
                    for entry, outcome in zip(declared, outcomes) if outcome['status'] != entry['on_fixture']]
        if violated:
            # Recorded by the stage-failure handler as fixture_checks/fixture_self_check.
            raise CommandError('fixture_self_check', 'probe self-check violated: ' + '; '.join(violated))
        if declared:
            _record(attempts, 'fixture_checks', 'ok', _elapsed(stage_started))

        stage, stage_started = 'subject', time.monotonic()
        _, subject_metrics = _subject(request, task, subject_profile, prompt, workspace)
        metrics['subject'] = subject_metrics
        _record(attempts, 'subject', 'ok', _elapsed(stage_started))
        # Snapshot before checks and judging: their own caches are not deliverables.
        patch, captured = _capture_patch(request, workspace), True
        metrics['code'] = code_metrics(workspace, patch)

        stage, stage_started = 'checks', time.monotonic()
        checks.extend(run_checks(task.get('checks', []), workspace, default_timeout=_timeout(task, 'check')))
        failed = [check['id'] for check in checks if check['status'] != 'pass']
        _record(attempts, 'checks', 'fail' if failed else 'ok', _elapsed(stage_started))
        if any(check['status'] == 'error' for check in checks):
            status = 'error'
            error = 'deterministic check error'
        elif failed:
            status, error = 'failed', 'failed checks: ' + ', '.join(failed)
        else:
            status = 'success'

        stage, stage_started = 'judge', time.monotonic()
        if status in {'success', 'failed'}:
            outcome = _judge_outcome(request, task, judge_profile, workspace, rubric, checks,
                                     artifact_dir, manifest)
            failure = outcome.get('failure')
            if failure is None:
                report = outcome['report']
                metrics['judge'] = outcome['metrics']
                manifest['judge_score'] = outcome['scorecard']['score']
                if outcome.get('fallback'):
                    # The declared fallback judged: never silently, so the manifest
                    # names the profile that produced the scorecard and keeps the
                    # primary's quota answer next to it.
                    manifest['judge_profile'] = outcome['fallback_profile']
                    metrics['judge_fallback'] = {'profile': outcome['fallback'], 'reason': outcome['kind'],
                                                 'primary': request.judge_profile}
                    report = _fallback_note(outcome['fallback'], request.judge_profile,
                                            outcome['detail']) + report
                    _record(attempts, 'judge', outcome['kind'], _elapsed(stage_started))
                    _record(attempts, 'judge_fallback', 'ok', _elapsed(stage_started))
                else:
                    _record(attempts, 'judge', 'ok', _elapsed(stage_started))
                manifest['metrics'] = metrics
            else:
                kind = outcome['kind']
                _record(attempts, 'judge', kind, _elapsed(stage_started))
                report = _fallback_report('judge ' + kind, outcome['detail'], checks)
                if status == 'success' or kind == 'provider_quota':
                    # An unscored grade is not the experiment's answer, and an
                    # exhausted provider ends the run instead of retrying it.
                    status, error = 'error', f'judge {kind}'
    except (CommandError, IsolationError, OSError, ValueError, KeyError, TypeError) as failure:
        kind = _failure_kind(failure)
        detail = str(failure)
        if kind == 'provider_quota':
            detail = _quota_diagnostic(artifact_dir, manifest, stage, stage, failure)
        _record(attempts, stage, kind, _elapsed(stage_started))
        if status != 'error' or error is None:
            status = 'timeout' if kind == 'timeout' else 'error'
            error = f'{stage} {kind}: {detail}'
    finally:
        if workspace is not None and not captured:
            patch = _capture_patch(request, workspace)
        if not report:
            report = _fallback_report(status, error, checks)
    started = datetime.fromisoformat(manifest['started_at']).timestamp()
    metrics['totals'] = _role_totals([metrics[name] for name in ('subject', 'judge') if name in metrics])
    metrics['wall_time_ms'] = max(0, round((datetime.now(timezone.utc).timestamp() - started) * 1000))
    metrics['patch_bytes'] = len(patch.encode('utf-8'))
    metrics['checks'] = {outcome: sum(1 for check in checks if check['status'] == outcome)
                         for outcome in ('pass', 'fail', 'error')}
    manifest['metrics'] = metrics
    manifest['status'] = status
    manifest['finished_at'] = _now()
    # The returned manifest names the artifacts it leaves behind, diagnostics included.
    manifest['artifacts'] = artifacts_api.declared(artifact_dir)
    artifacts_api.write_artifacts(artifact_dir, manifest, patch, report)
    return manifest
