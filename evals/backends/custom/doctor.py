"""Read-only readiness checks and the small set of safe, ownable repairs.

Nothing here reads credentials, auth files or the inherited environment:
OpenCode reads its own credentials, and every environment question is answered
by asking a tool (`opencode --version`, `uv cache dir`, a `bwrap` probe) rather
than by inspecting variables. `doctor --repair` only touches what this backend
owns — the git-ignored history directory and the generated knowledge index.
Anything else becomes an explicit request for the human, with the exact command.

The run gate in ``evals/core/cli.py`` refuses to start unless this report says
``success``, so a broken prerequisite (no OpenCode, no usable isolation, a
corrupt profile record) fails closed instead of running with weaker isolation.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shlex
import shutil
import tempfile

from evals.core import sandbox
from evals.core.checks import run_process
from evals.core.knowledge import generate_index, knowledge_path, sanitize
from evals.core.profiles import load_profile
from evals.core.selection import Selection

_HISTORY = ('evals', 'history')
_CONFIG_MARKERS = ('OPENCODE_CONFIG_DIR', 'OPENCODE_DISABLE_PROJECT_CONFIG', 'OPENCODE_PURE')

# Readiness means "this host can run the sandbox the core builds", so the probes
# have the shape of the core's own bubblewrap invocation instead of a version test.
_PROBE = ('bwrap', '--die-with-parent', '--unshare-pid', '--ro-bind', '/', '/',
          '--proc', '/proc', '--tmpfs', '/tmp', '--', '/bin/true')
_PROBE_NET = ('bwrap', '--die-with-parent', '--unshare-pid', '--ro-bind', '/', '/',
              '--proc', '/proc', '--tmpfs', '/tmp', '--unshare-net', '--', '/bin/true')
_PROBE_TIMEOUT = 20.0
_HOST_REMEDY = ('allow unprivileged user namespaces for bubblewrap on this host (Ubuntu >= 24.04 sets '
                'kernel.apparmor_restrict_unprivileged_userns=1 and then needs an AppArmor profile '
                'granting userns to /usr/bin/bwrap); a host change the human must approve')


def _check(identifier: str, status: str, detail: str, *, blocking: bool, remedy: str | None = None) -> dict:
    return {'id': identifier, 'status': status, 'detail': detail, 'blocking': blocking, 'remedy': remedy}


def _run(command: list[str], repo_root: Path, timeout: float = 20.0) -> tuple[int, str]:
    result = run_process(command, cwd=repo_root, timeout=timeout)
    return result.returncode, (result.stdout + result.stderr).strip()


def _opencode(repo_root: Path) -> dict:
    if shutil.which('opencode') is None:
        return _check('opencode', 'fail', 'opencode is not on PATH', blocking=True,
                      remedy='install OpenCode with the human; installation and updates are never automatic')
    code, output = _run(['opencode', '--version'], repo_root)
    if code:
        return _check('opencode', 'fail', f'opencode --version exited {code}: {sanitize(output)[:300]}',
                      blocking=True,
                      remedy='repair the OpenCode installation with the human before running')
    version = output.splitlines()[0] if output else 'unknown'
    return _check('opencode', 'ok', f'opencode {version}', blocking=True)


def _sandbox_path(repo_root: Path) -> str | None:
    """The PATH the core pins inside bubblewrap, read from the command it builds."""
    try:
        argv = sandbox.isolated_command(['opencode', 'run', '--help'], repo_root, role='subject')
    except (ValueError, OSError):
        return None
    for index, argument in enumerate(argv[:-2]):
        if argument == '--setenv' and argv[index + 1] == 'PATH':
            return argv[index + 2]
    return None


def _sandbox(repo_root: Path) -> dict:
    if shutil.which('bwrap') is None:
        return _check('sandbox', 'fail', 'bubblewrap (bwrap) is not installed', blocking=True,
                      remedy='install bubblewrap; the core refuses to run without an OS sandbox')
    for label, probe in (('pid namespaces', _PROBE), ('network namespaces', _PROBE_NET)):
        code, output = _run(list(probe), repo_root, timeout=_PROBE_TIMEOUT)
        if code:
            return _check('sandbox', 'fail', f'{label} unavailable: {sanitize(output)[:300]}',
                          blocking=True, remedy=_HOST_REMEDY)
    path = _sandbox_path(repo_root)
    tool = shutil.which('opencode', path=path) if path else None
    if tool is None:
        return _check('sandbox', 'fail',
                      f'opencode is not on the sandbox PATH ({path or "the core set no PATH"}); the subject '
                      'cannot start inside bubblewrap', blocking=True,
                      remedy='install OpenCode under /usr (for example /usr/local/bin): the sandbox binds '
                             '/usr, /bin and /lib, never the host home')
    code, output = _run([tool, '--version'], repo_root)
    if code:
        return _check('sandbox', 'fail', f'{tool} --version exited {code}: {sanitize(output)[:200]}',
                      blocking=True,
                      remedy='repair that OpenCode installation; it is the binary the subject runs')
    version = output.splitlines()[0] if output else 'unknown'
    store = sandbox.AUTH_STORE
    credentials = (f'credentials from {store} (read-only)' if store.is_file()
                   else f'no credential store at {store}; a provider that needs one must inherit it')
    return _check('sandbox', 'ok',
                  f'bubblewrap isolates pid and network namespaces; the subject runs {tool} ({version}); '
                  + credentials, blocking=True)


def _uv_cache(repo_root: Path) -> dict:
    if shutil.which('uv') is None:
        return _check('uv_cache', 'fail', 'uv is not on PATH', blocking=False,
                      remedy='install uv; the runbook command and the runner both use it')
    code, output = _run(['uv', 'cache', 'dir'], repo_root)
    if code:
        return _check('uv_cache', 'fail', f'uv cache dir exited {code}: {sanitize(output)[:300]}', blocking=False,
                      remedy='inspect the uv installation with the human')
    directory = Path(output.splitlines()[0].strip()) if output else None
    populated = directory is not None and directory.is_dir() and any(directory.iterdir())
    if not populated:
        return _check('uv_cache', 'fail', 'the uv cache is missing or empty', blocking=False,
                      remedy='prewarm the cache with network access and the human\'s approval; '
                             'the sandbox mounts it read-only and refreshing it writes outside the workspace')
    return _check('uv_cache', 'ok', 'a warmed uv cache is present', blocking=False)


def _profiles(repo_root: Path) -> dict:
    root = knowledge_path(repo_root, 'providers')
    files = sorted(root.glob('*.json')) if root.is_dir() else []
    if not files:
        return _check('profiles', 'fail', 'no verified provider/model profile is recorded', blocking=False,
                      remedy='run cli.py profiles --provider <alias>, let the human choose, then record the '
                             'profile after a successful smoke run')
    found, invalid = [], []
    for path in files:
        try:
            profile = load_profile(repo_root, path.stem)
        except (ValueError, OSError) as error:
            invalid.append(f'{path.stem}: {sanitize(str(error))[:200]}')
            continue
        found.append(f"{path.stem} ({profile['role']}, {profile['provider']}/{profile['model']})")
    if invalid:
        return _check('profiles', 'fail', 'invalid profile records: ' + '; '.join(invalid), blocking=True,
                      remedy='repair or remove the invalid profile record; a corrupt record can never be used')
    return _check('profiles', 'ok', 'verified profiles: ' + ', '.join(found), blocking=False)


def _config_scope(repo_root: Path) -> dict:
    """Prove the shared core still pins OpenCode policy, instead of trusting it."""
    try:
        subject = sandbox.isolated_command(['opencode', 'run', '--help'], repo_root, role='subject')
        checks = sandbox.isolated_command(['/bin/true'], repo_root, role='check')
    except (ValueError, OSError) as error:
        return _check('config_scope', 'fail', f'isolation policy cannot be built: {error}', blocking=True,
                      remedy='the shared core isolation contract changed; review evals/core/sandbox.py')
    problems = [marker for marker in _CONFIG_MARKERS if marker not in subject]
    if '--unshare-net' not in checks or '--clearenv' not in checks:
        problems.append('network namespace and cleared environment for checks')
    if problems:
        return _check('config_scope', 'fail', 'isolated configuration is no longer enforced: '
                      + ', '.join(problems), blocking=True,
                      remedy='the shared core isolation contract changed; review evals/core/sandbox.py')
    return _check('config_scope', 'ok',
                  'the core pins OPENCODE_CONFIG_DIR, project-config discovery, pure mode and an '
                  'isolated config per role; provider credentials are read only by OpenCode', blocking=True)


# The host locations that hold the human's own OpenCode harness: global config,
# skills, plugins, the store (sessions, snapshots, repos), cache, state, plus the
# foreign agent skill directories OpenCode also scans (observed via `debug skill`).
# The audit asserts every one of them is invisible inside the sandbox.
_AUDIT_GLOBAL_SOURCES = ('.config/opencode', '.local/share/opencode', '.cache/opencode',
                         '.local/state/opencode', '.opencode', '.claude/skills',
                         '.agents/skills')

_AUDIT_PROBE = r'''
import json, os, sys
from pathlib import Path

def listing(path):
    p = Path(path)
    return None if not p.is_dir() else sorted(str(child) for child in p.iterdir())

report = {
    'visible': {path: Path(path).exists() for path in sys.argv[1:]},
    'root_entries': sorted(p.name for p in Path('/').iterdir()),
    'auth_readable': os.access('/run/xdg/data/opencode/auth.json', os.R_OK),
}
print(json.dumps(report))
'''


def audit_targets() -> list[str]:
    """Every host path that holding the user's harness would make the sandbox dirty."""
    home = Path.home()
    return [str(home / source) for source in _AUDIT_GLOBAL_SOURCES] + [str(home)]


def audit_views(repo_root: Path, workdir: Path) -> dict:
    """Execute the sandbox and collect what it actually shows.

    Two views are probed — the OpenCode process itself (``role='subject'``) and one
    subject command routed through the materialized eval shell — plus what OpenCode
    reports as its effective configuration and session skills. A throwaway
    workspace is materialized under ``workdir``; the caller removes it.
    """
    task = {'id': 'isolation-audit', 'materialize': []}
    workspace = sandbox.materialize(repo_root, task, Selection((), (), (), ()), workdir)
    targets = audit_targets()
    probe = workspace / '.audit-probe.py'
    probe.write_text(_AUDIT_PROBE, encoding='utf-8')
    inner = 'python3 /workspace/.audit-probe.py ' + ' '.join(shlex.quote(t) for t in targets)
    views: dict = {}
    for name, command, timeout in (
            ('process', ['python3', '.audit-probe.py', *targets], 60.0),
            ('command', ['/control/eval-shell', '-c', inner], 60.0),
            ('config', ['opencode', 'debug', 'config'], 60.0),
            ('skills', ['opencode', 'debug', 'skill'], 120.0)):
        result = run_process(sandbox.isolated_command(command, workspace, role='subject'),
                             cwd=workspace, timeout=timeout)
        raw = result.stdout.strip()
        try:
            views[name] = json.loads(raw)
        except ValueError:
            views[name] = None
            views[name + '_raw'] = (raw[-300:] + ' | ' + result.stderr[-300:]).strip()
    probe.unlink(missing_ok=True)
    return views


def audit_verdict(views: dict) -> list[str]:
    """Every way the sandbox still shows a host harness source; empty means clean."""
    violations = []
    for view in ('process', 'command'):
        answer = views.get(view)
        if not isinstance(answer, dict) or not isinstance(answer.get('visible'), dict):
            violations.append(f'{view} view: the visibility probe produced no verdict')
            continue
        violations += [f'{view} view: {path} is visible' for path, seen
                       in answer['visible'].items() if seen]
        if view == 'command' and answer.get('auth_readable'):
            violations.append('command view: the provider credential store is readable')
    expected = sandbox.configuration()
    config = views.get('config')
    if not isinstance(config, dict) or not config:
        violations.append('effective config: OpenCode reported nothing')
    else:
        violations += [f'effective config: {key} differs from the materialized policy'
                       for key in ('plugin', 'mcp', 'lsp', 'formatter', 'share', 'autoupdate',
                                   'instructions', 'experimental')
                       if config.get(key) != expected.get(key)]
        permissions = config.get('permission') or {}
        if permissions != expected.get('permission'):
            violations.append('effective config: permissions differ from the materialized policy')
        # The one gate the policy owns: with web access enabled for the subject,
        # a single external read is the one way the mounted credential leaves.
        if permissions.get('external_directory') != 'deny':
            violations.append('effective config: external_directory is not denied')
    skills = views.get('skills')
    if not isinstance(skills, list):
        violations.append('skills: OpenCode reported no skill list')
    else:
        home = str(Path.home())
        violations += ['skills: a session skill resolves under the host home'
                       for skill in skills
                       if isinstance(skill, dict) and str(skill.get('location', '')).startswith(home)]
    return violations


def _isolation_audit(repo_root: Path) -> dict:
    """Run the real sandbox and fail unless no host harness source is visible."""
    try:
        base = repo_root / 'memory/.tmp/evals'
        base.mkdir(parents=True, exist_ok=True)
        workdir = Path(tempfile.mkdtemp(prefix='doctor-audit-', dir=base))
    except OSError as error:
        return _check('isolation_audit', 'fail', f'no scratch directory for the audit: {error}',
                      blocking=True, remedy='create a writable memory/.tmp inside the repository')
    try:
        views = audit_views(repo_root, workdir)
    except (ValueError, OSError) as error:
        return _check('isolation_audit', 'fail',
                      f'the audit could not run: {sanitize(str(error))[:300]}', blocking=True,
                      remedy='review evals/core/sandbox.py; the isolation contract changed')
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    violations = audit_verdict(views)
    if violations:
        return _check('isolation_audit', 'fail', 'the sandbox still shows host harness sources: '
                      + '; '.join(sanitize(violation) for violation in violations), blocking=True,
                      remedy='mask the source in evals/core/sandbox.py (bind list or config policy), '
                             'or keep new OpenCode load paths out of the sandbox; update the audit '
                             'targets in doctor.py alongside')
    return _check('isolation_audit', 'ok',
                  'neither the OpenCode process nor a subject command sees a host harness source; '
                  'the effective config matches the materialized policy and no session skill '
                  'resolves under the host home', blocking=True)


def _history(repo_root: Path) -> dict:
    directory = repo_root.joinpath(*_HISTORY)
    if directory.is_dir() and os.access(directory, os.W_OK):
        return _check('history', 'ok', 'the run history directory is writable', blocking=True)
    return _check('history', 'fail', 'the run history directory is missing or read-only', blocking=True,
                  remedy='create the git-ignored evals/history directory (doctor --repair does it)')


def _repairs(repo_root: Path, checks: list[dict]) -> list[dict]:
    """Apply only what this backend owns; everything else stays a human request."""
    applied = []
    if not knowledge_path(repo_root, 'INDEX.md').is_file():
        generate_index(repo_root)
        applied.append({'action': 'generate_knowledge_index', 'result': 'created'})
    if next(check for check in checks if check['id'] == 'history')['status'] == 'fail':
        try:
            repo_root.joinpath(*_HISTORY).mkdir(parents=True, exist_ok=True)
        except OSError:
            # The check keeps reporting the problem; a failed repair is not claimed as applied.
            return applied
        applied.append({'action': 'create_history_directory', 'result': 'created'})
    return applied


def inspect(repo_root: Path, identity: dict, *, repair: bool = False) -> dict:
    """Structured readiness report for ``cli.py doctor --backend custom``.

    Checks always run read-only first; repairs happen after, and the affected
    checks are re-run so the report shows what is true now, not what was true
    before the repair.
    """
    repo_root = Path(repo_root)
    checks = [_opencode(repo_root), _sandbox(repo_root), _uv_cache(repo_root),
              _profiles(repo_root), _config_scope(repo_root), _isolation_audit(repo_root),
              _history(repo_root)]
    repairs = []
    if repair:
        repairs = _repairs(repo_root, checks)
        if repairs:
            checks = [check if check['id'] != 'history' else _history(repo_root) for check in checks]
    blocking = [check['id'] for check in checks if check['blocking'] and check['status'] == 'fail']
    notes = ['the runner never reads auth files or the process environment; OpenCode owns credentials',
             'cancelled and failed attempts keep their artifacts under evals/history']
    return {
        'name': identity['name'],
        'version': identity['version'],
        'status': 'error' if blocking else 'success',
        'isolation': 'sandbox',
        'repair': repair,
        'checks': checks,
        'repairs': repairs,
        'needs_human': [check['remedy'] for check in checks if check['status'] == 'fail' and check['remedy']],
        'notes': notes,
    }
