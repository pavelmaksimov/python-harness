"""Execution-layer tests: sandbox materialization, isolation, processes and runs."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import textwrap
import time
import unittest
from datetime import datetime
from unittest import mock

from evals.core import checks, execute, sandbox
from evals.core.artifacts import read_manifest
from evals.core.backend_api import RunRequest
from evals.core.checks import CommandError, ProcessResult, parse_opencode, run_process
from evals.core.judge import normalize_scorecard
from evals.core.profiles import resolve_fallback
from evals.core.selection import Selection

ROOT = Path(__file__).resolve().parents[2]
SELECTION = Selection(include_numbers=(6, 7, 9), exclude_numbers=(),
                      numbers=(6, 7, 9),
                      harness_ids=('python-architecture', 'python-fsm', 'python-stdlib-first-review'))
STREAM = ('{"type":"text","part":{"text":"%s"}}\n'
          '{"type":"step_finish","part":{"tokens":{"input":5,"output":7,"reasoning":3,'
          '"cache":{"read":11,"write":2}},"cost":0.25}}\n')
# The answer one real judge run received from zai-coding-plan on 2026-09-18: a
# five-hour usage limit with a stated reset, not throttling to retry.
QUOTA_SENTENCE = 'Usage limit reached for 5 hour. Your limit will reset at 2026-09-18 20:18:27'
QUOTA_EVENT = {
    'type': 'error', 'timestamp': 1789721530425, 'sessionID': 'ses_f4c49d5b5ffeXaFUg1mx89QkUS',
    'error': {'name': 'APIError', 'data': {
        'message': QUOTA_SENTENCE, 'statusCode': 429, 'isRetryable': True,
        'responseHeaders': {'date': 'Fri, 18 Sep 2026 08:52:10 GMT',
                            'x-log-id': '2026091816521079e240a0691045bb'},
        'responseBody': '{"error":{"code":"1308","message":"' + QUOTA_SENTENCE + '"}}',
        'metadata': {'url': 'https://api.z.ai/api/coding/paas/v4/chat/completions'}}},
}


def profile(role: str) -> dict:
    """A verified fake profile: real proof fields are mandatory, never assumed."""
    stamp = '2026-09-17T00:00:00+00:00'
    return {
        'provider': 'fake', 'model': 'fake-model', 'variant': None,
        'friendly_name': 'Fake model', 'role': role, 'opencode_version': '0.0.0-test',
        'metadata': {'source': 'test'}, 'verification_run_id': 'verify-1',
        'succeeded_at': stamp, 'human_selected': True,
        'verification': {'status': 'success', 'run_id': 'verify-1', 'succeeded_at': stamp,
                         'provider': 'fake', 'model': 'fake-model', 'variant': None,
                         'opencode_version': '0.0.0-test'},
    }


def task(**overrides) -> dict:
    base = {
        'id': 'demo', 'base_fixture': 'evals/_fixtures/base-project',
        'fixture': 'evals/tasks/demo/fixture',
        'materialize': [
            {'kind': 'rule', 'from': 'harnesses/rules/python-architecture/context', 'to': 'AGENTS.md',
             'harness_id': 'python-architecture'},
            {'kind': 'rule', 'from': 'harnesses/rules/python-libs/context/python-fsm.mdc', 'to': 'AGENTS.md',
             'harness_id': 'python-fsm'},
            {'kind': 'skill', 'from': 'harnesses/skills/python-stdlib-first-review',
             'to': '.opencode/skills/python-stdlib-first-review',
             'harness_id': 'python-stdlib-first-review'},
            {'kind': 'template', 'from': 'harnesses/rules/python-tooling/PYPROJECT.toml',
             'to': 'pyproject.toml'},
        ],
        'checks': [{'id': 'smoke', 'kind': 'shell', 'command': ['/bin/sh', '-c', 'exit 0']}],
        'prompt': 'Implement the order domain.', 'rubric': {'criteria': [{'id': 'structure'}, {'id': 'tests'}]},
    }
    base.update(overrides)
    return base


def flag_values(argv: list[str], flag: str) -> dict:
    """Read `flag value` pairs from a constructed command line."""
    return {argv[index + 1]: argv[index + 2] for index, item in enumerate(argv) if item == flag}


def repository(root: Path, probe: dict | None = None) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / 'VERSION').write_text('1.3.0\n', encoding='utf-8')
    fixture = root / 'evals/_fixtures/base-project'
    fixture.mkdir(parents=True, exist_ok=True)
    (fixture / 'app.py').write_text('print("base")\n', encoding='utf-8')
    probe_fixture = root / 'evals/tasks/demo/fixture'
    probe_fixture.mkdir(parents=True, exist_ok=True)
    (probe_fixture / 'orders.py').write_text('ORDERS = []\n', encoding='utf-8')
    rules = root / 'harnesses/rules/python-architecture/context'
    rules.mkdir(parents=True, exist_ok=True)
    (rules / 'python-architecture.mdc').write_text(
        '---\ndescription: MUST USE for architecture\n---\nRule body alpha.\n', encoding='utf-8')
    (rules / 'python-entity.mdc').write_text('Rule body beta.\n', encoding='utf-8')
    tooling = root / 'harnesses/rules/python-tooling'
    tooling.mkdir(parents=True, exist_ok=True)
    (tooling / 'PYPROJECT.toml').write_text('[project]\nname = "demo"\n', encoding='utf-8')
    fsm = root / 'harnesses/rules/python-libs/context'
    fsm.mkdir(parents=True, exist_ok=True)
    (fsm / 'python-fsm.mdc').write_text('FSM body.\n', encoding='utf-8')
    skill = root / 'harnesses/skills/python-stdlib-first-review'
    skill.mkdir(parents=True, exist_ok=True)
    (skill / 'SKILL.md').write_text('# stdlib first\n', encoding='utf-8')
    tasks = root / 'evals/tasks/demo'
    tasks.mkdir(parents=True, exist_ok=True)
    (tasks / 'task.json').write_text(json.dumps(probe if probe is not None else task()), encoding='utf-8')
    providers = root / 'evals/knowledge/providers'
    providers.mkdir(parents=True, exist_ok=True)
    for alias, role in (('subject', 'subject'), ('judge', 'judge')):
        (providers / f'{alias}.json').write_text(json.dumps(profile(role)), encoding='utf-8')
    return root


class SandboxTests(unittest.TestCase):
    def setUp(self):
        base = ROOT / 'memory/.tmp/evals'
        base.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=base)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        repository(self.root)
        self.workdir = self.root / 'runs/run-1'

    def materialize(self, probe: dict | None = None, selection: Selection = SELECTION) -> Path:
        return sandbox.materialize(self.root, probe or task(), selection, self.workdir)

    def test_materialize_builds_workspace_from_fixture_rules_skills_and_templates(self):
        workspace = self.materialize()
        self.assertEqual((workspace / 'app.py').read_text(encoding='utf-8'), 'print("base")\n')
        self.assertEqual((workspace / 'orders.py').read_text(encoding='utf-8'), 'ORDERS = []\n')
        self.assertEqual((workspace / 'pyproject.toml').read_text(encoding='utf-8'), '[project]\nname = "demo"\n')
        agents = (workspace / 'AGENTS.md').read_text(encoding='utf-8')
        self.assertEqual(agents, 'Rule body alpha.\n\nRule body beta.\n\nFSM body.\n')
        self.assertNotIn('---', agents)
        self.assertTrue((workspace / '.opencode/skills/python-stdlib-first-review/SKILL.md').is_file())
        self.assertTrue((self.workdir / 'control/subject/skills/python-stdlib-first-review/SKILL.md').is_file())
        self.assertEqual(list((self.workdir / 'control/judge/skills').iterdir()), [])
        self.assertEqual(sorted(p.name for p in (self.workdir / 'control').iterdir()),
                         ['eval-shell', 'judge', 'subject'])
        self.assertTrue(os.access(self.workdir / 'control/eval-shell', os.X_OK))
        self.assertEqual(sorted(execute._relative_files(self.workdir / 'baseline')),
                         sorted(execute._relative_files(workspace)))

    def test_probe_specific_entries_are_filtered_by_selection(self):
        probe = task(materialize=[
            {'kind': 'rule', 'from': 'harnesses/rules/python-architecture/context', 'to': 'AGENTS.md',
             'harness_id': 'python-architecture'},
            {'kind': 'rule', 'from': 'harnesses/rules/python-libs/context/python-fsm.mdc', 'to': 'AGENTS.md',
             'harness_id': 'python-fsm'},
        ])
        narrow = Selection(include_numbers=(6,), exclude_numbers=(), numbers=(6,),
                           harness_ids=('python-architecture',))
        workspace = self.materialize(probe, narrow)
        self.assertEqual((workspace / 'AGENTS.md').read_text(encoding='utf-8').strip(),
                         'Rule body alpha.\n\nRule body beta.')

    def test_materialize_rejects_escapes_symlinks_and_secret_inputs(self):
        cases = (
            ({'kind': 'rule', 'from': 'harnesses/rules/python-fsm/../../../../etc/passwd',
              'to': 'AGENTS.md'}, 'confined'),
            ({'kind': 'rule', 'from': 'evals/knowledge/providers/subject.json', 'to': 'AGENTS.md'}, 'knowledge'),
            ({'kind': 'rule', 'from': 'harnesses/rules/python-libs/context/python-fsm.mdc', 'to': '.git/config'}, '.git'),
            ({'kind': 'skill', 'from': 'harnesses/skills/python-stdlib-first-review',
              'to': 'skills'}, 'opencode'),
        )
        for index, (entry, message) in enumerate(cases):
            with self.subTest(entry=entry), self.assertRaisesRegex(ValueError, message):
                sandbox.materialize(self.root, task(materialize=[entry]), SELECTION,
                                    self.root / 'runs' / f'reject-{index}')
        link = self.root / 'harnesses/rules/python-tooling/link.mdc'
        link.symlink_to(self.root / 'harnesses/rules/python-libs/context/python-fsm.mdc')
        with self.assertRaisesRegex(ValueError, 'Symlink'):
            sandbox.materialize(self.root, task(materialize=[
                {'kind': 'rule', 'from': 'harnesses/rules/python-tooling', 'to': 'AGENTS.md',
                 'harness_id': 'python-architecture'}]), SELECTION, self.root / 'runs/link')
        # A probe that ships its own manifest would hand the subject the rubric
        # and the exact check commands, so the manifest is never an input.
        with self.assertRaisesRegex(ValueError, 'task.json'):
            sandbox.materialize(self.root, task(fixture='evals/tasks/demo'), SELECTION,
                                self.root / 'runs/manifest')
        (self.root / 'evals/tasks/demo/fixture/AGENTS.md').write_text('hijacked\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'instructions'):
            self.materialize()

    def test_materialize_rejects_unknown_entry_kinds_and_nonempty_run_dirs(self):
        with self.assertRaisesRegex(ValueError, 'Unknown materialize entry kind'):
            sandbox.materialize(self.root, task(materialize=[
                {'kind': 'docs', 'from': 'harnesses/rules/python-fsm', 'to': 'docs'}]), SELECTION,
                self.root / 'runs/kind')
        occupied = self.root / 'runs/occupied'
        occupied.mkdir(parents=True)
        (occupied / 'stray.txt').write_text('x', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'must be empty'):
            sandbox.materialize(self.root, task(), SELECTION, occupied)

    def test_configuration_denies_only_external_reads(self):
        subject = sandbox.configuration()
        # The policy denies no tool: anything absent keeps the pinned default
        # (`'*': allow`), and the boundary is the container, not this map. The one
        # gate it keeps is not a tool: the credential guard on reads outside
        # /workspace.
        self.assertEqual(subject['permission'], {
            'external_directory': 'deny',
            'read': 'allow', 'edit': 'allow', 'write': 'allow', 'bash': 'allow',
        }, 'the subject keeps every tool, including the web tools, and loses only reads outside /workspace')
        self.assertIs(subject['lsp'], True)
        self.assertIs(subject['formatter'], True)
        self.assertEqual(subject['share'], 'disabled')
        self.assertIs(subject['autoupdate'], False)
        self.assertEqual(subject['plugin'], [])
        self.assertEqual(subject['mcp'], {})
        self.assertEqual(subject['experimental'], {'openTelemetry': False})
        judge = sandbox.configuration(readonly=True)
        self.assertEqual(judge['permission'], {
            'external_directory': 'deny',
            'read': 'allow', 'edit': 'deny', 'write': 'deny', 'bash': 'deny',
        }, 'the judge reads the workspace and never writes to it')


class ShellWrapperTests(unittest.TestCase):
    """The subject's SHELL forwards any single command into the bubblewrap boundary."""

    def setUp(self):
        base = ROOT / 'memory/.tmp/evals'
        base.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=base)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'repo'
        repository(self.root)
        self.workspace = sandbox.materialize(self.root, task(), SELECTION, Path(self.temp.name) / 'run')
        self.shell = str(Path(self.temp.name) / 'run/control/eval-shell')
        # A stand-in for bubblewrap: it records the command it was handed instead of
        # running it, so the wrapper's own contract is testable on any host.
        self.record = Path(self.temp.name) / 'bwrap-args'
        self.bin = Path(self.temp.name) / 'bin'
        self.bin.mkdir()
        bwrap = self.bin / 'bwrap'
        bwrap.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > {self.record}\n', encoding='utf-8')
        bwrap.chmod(0o755)

    def evaluate(self, text: str):
        path = f'{self.bin}{os.pathsep}{os.environ["PATH"]}'
        with mock.patch.dict(os.environ, {'PATH': path}):
            return run_process([sys.executable, self.shell, '-c', text], cwd=self.workspace, timeout=30)

    def test_any_command_reaches_the_isolated_runner(self):
        for text in ('git status', 'git log', 'cat /etc/passwd', 'git diff ../../etc/passwd',
                     'echo hi; ls | wc -l'):
            with self.subTest(text=text):
                self.record.unlink(missing_ok=True)
                result = self.evaluate(text)
                self.assertEqual(result.returncode, 0, result.stderr)
                argv = self.record.read_text(encoding='utf-8').splitlines()
                self.assertIn('--unshare-net', argv, 'shell commands keep their own network namespace')
                masked = [argv[index + 1] for index, item in enumerate(argv[:-1]) if item == '--tmpfs']
                self.assertIn('/run/xdg/data', masked,
                              'shell commands must not read the credential the provider process holds')
                self.assertIn('/dev', [argv[index + 1] for index, item in enumerate(argv[:-1])
                                       if item == '--dev'],
                              'commands need a writable /dev: redirecting to /dev/null is routine')
                self.assertEqual(argv[-4:], ['--', '/bin/sh', '-c', text],
                                 'the command reaches the shell unchanged')

    def test_only_single_command_invocations_are_accepted(self):
        result = run_process([sys.executable, self.shell, '--version'], cwd=self.workspace, timeout=30)
        self.assertEqual((result.returncode, result.stderr.strip()),
                         (1, 'eval shell: only a single command is supported'))

    def test_the_shell_defines_its_own_system_surface(self):
        """Commands inherit a pinned system surface, never the root the outer sandbox has."""
        self.record.unlink(missing_ok=True)
        result = self.evaluate('git status')
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = self.record.read_text(encoding='utf-8').splitlines()
        binds = {argv[index + 2] for index, item in enumerate(argv[:-2]) if item == '--ro-bind'}
        self.assertNotIn('/', binds, 'a root bind would expose whatever the outer sandbox gains')
        self.assertNotIn(str(Path.home()), binds, 'the host home is never command-visible')
        for system in ('/usr', '/bin', '/lib', '/lib64'):
            if Path(system).exists():
                self.assertIn(system, binds, f'{system} is the system surface commands may read')
        self.assertNotIn('/home', argv)


class IsolationTests(unittest.TestCase):
    def setUp(self):
        base = ROOT / 'memory/.tmp/evals'
        base.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=base)
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name) / 'run/workspace'
        (Path(self.temp.name) / 'run/control').mkdir(parents=True)

    def test_the_inputs_the_policy_no_longer_guards_are_bound_read_only(self):
        """The policy gave up write protection for these paths; the container keeps it."""
        (self.workspace / '.opencode').mkdir(parents=True)
        (self.workspace / '.git').mkdir()
        (self.workspace / 'AGENTS.md').write_text('rules\n', encoding='utf-8')
        for role in ('subject', 'judge'):
            with self.subTest(role=role):
                argv = sandbox.isolated_command(['opencode', 'run'], self.workspace, role=role)
                binds = flag_values(argv, '--ro-bind')
                for protected in ('AGENTS.md', '.opencode', '.git'):
                    self.assertEqual(binds[str(self.workspace / protected)], f'/workspace/{protected}',
                                     'the subject may edit anything the sandbox itself does not freeze')

    def test_checks_require_a_network_namespace_and_a_clean_environment(self):
        argv = sandbox.isolated_command(['/bin/sh', '-c', 'exit 0'], self.workspace)
        self.assertIn('--unshare-net', argv)
        self.assertIn('--clearenv', argv)
        self.assertIn('--die-with-parent', argv)
        for role in ('subject', 'judge'):
            shared = sandbox.isolated_command(['opencode', 'run'], self.workspace, role=role,
                                              readonly=role == 'judge')
            self.assertNotIn('--unshare-net', shared)
            settings = flag_values(shared, '--setenv')
            unset = [shared[index + 1] for index, item in enumerate(shared) if item == '--unsetenv']
            for key in ('OPENCODE_PERMISSION', 'OTEL_EXPORTER_OTLP_ENDPOINT',
                        'NODE_OPTIONS', 'LD_PRELOAD'):
                self.assertIn(key, unset)
            self.assertEqual(settings['OPENCODE_DISABLE_PROJECT_CONFIG'], 'true')
            self.assertEqual(settings['OPENCODE_DISABLE_AUTOUPDATE'], 'true')
            self.assertEqual(settings['OPENCODE_PURE'], '1')
            self.assertEqual(settings['OPENCODE_CONFIG_DIR'], f'/control/{role}')
            self.assertEqual(settings['OPENCODE_CONFIG'], f'/control/{role}/opencode.json')
            self.assertEqual(settings['SHELL'], '/control/eval-shell')
            self.assertIn('/run/xdg/config/opencode/skills', shared)
            self.assertEqual(json.loads(settings['OPENCODE_CONFIG_CONTENT'])['share'], 'disabled')
            # The policy files are read-only, the directory holding them is not, and
            # only this role's configuration exists inside the sandbox.
            self.assertEqual([shared[index + 1] for index, item in enumerate(shared) if item == '--tmpfs'],
                             ['/tmp', '/control'])
            binds = flag_values(shared, '--ro-bind')
            self.assertEqual(binds[str(self.workspace.parent / 'control' / role / 'opencode.json')],
                             f'/control/{role}/opencode.json')
            other = 'judge' if role == 'subject' else 'subject'
            self.assertNotIn(f'/control/{other}', ' '.join(shared))
        readonly = sandbox.isolated_command(['opencode', 'run'], self.workspace, role='judge', readonly=True)
        self.assertIn('--ro-bind', readonly)
        self.assertEqual(readonly[readonly.index(str(self.workspace)) - 1], '--ro-bind')
        with self.assertRaises(ValueError):
            sandbox.isolated_command([], self.workspace)
        with self.assertRaises(ValueError):
            sandbox.isolated_command(['true'], self.workspace, role='unknown')

    def test_the_credential_store_is_mounted_read_only_for_open_roles_only(self):
        store = Path(self.temp.name) / 'auth.json'
        store.write_text('{"provider": {}}', encoding='utf-8')
        with mock.patch.object(sandbox, 'AUTH_STORE', store):
            for role in ('subject', 'judge'):
                argv = sandbox.isolated_command(['opencode', 'run'], self.workspace, role=role)
                binds = flag_values(argv, '--ro-bind')
                self.assertEqual(binds[str(store)], '/run/xdg/data/opencode/auth.json')
                directories = [argv[index + 1] for index, item in enumerate(argv) if item == '--dir']
                for directory in ('/run/xdg/data', '/run/xdg/data/opencode'):
                    self.assertIn(directory, directories)
            self.assertNotIn(str(store), sandbox.isolated_command(['/bin/true'], self.workspace),
                             'shell checks never see a credential')
        missing = Path(self.temp.name) / 'absent-auth.json'
        with mock.patch.object(sandbox, 'AUTH_STORE', missing):
            argv = sandbox.isolated_command(['opencode', 'run'], self.workspace, role='subject')
        self.assertNotIn('/run/xdg/data/opencode/auth.json', argv,
                         'a host without a store mounts nothing instead of an empty file')
        directories = [argv[index + 1] for index, item in enumerate(argv) if item == '--dir']
        self.assertIn('/run/xdg/data', directories,
                      'the masked directory must exist for the shell to mask it')

    def test_missing_bubblewrap_fails_closed_instead_of_running_on_the_host(self):
        empty = Path(self.temp.name) / 'empty-path'
        empty.mkdir()
        with mock.patch.dict(os.environ, {'PATH': str(empty)}):
            with self.assertRaisesRegex(checks.IsolationError, 'bubblewrap'):
                checks.run_isolated(['/bin/sh', '-c', 'exit 0'], self.workspace, timeout=5)

    def test_bubblewrap_setup_failure_is_never_reported_as_a_check_result(self):
        failure = ProcessResult(1, '', 'bwrap: setting up uid map: Permission denied\n', 4)
        with mock.patch.object(checks, 'run_process', return_value=failure):
            with self.assertRaisesRegex(checks.IsolationError, 'setting up uid map'):
                checks.run_isolated(['/bin/sh', '-c', 'exit 0'], self.workspace, timeout=5)

    def test_checks_fail_closed_when_the_host_cannot_create_namespaces(self):
        """Either isolation works, or the check is an error naming isolation."""
        results = checks.run_checks([{'id': 'smoke', 'kind': 'shell', 'command': ['/bin/sh', '-c', 'exit 0']}],
                                    self.workspace)
        if results[0]['status'] != 'pass':
            self.assertEqual(results[0]['status'], 'error')
            self.assertRegex(results[0]['evidence'], 'bwrap|bubblewrap|namespac')
        nonshell = checks.run_checks([{'id': 'api', 'kind': 'http', 'command': 'curl'}], self.workspace)
        self.assertEqual(nonshell, [{'id': 'api', 'status': 'error',
                                     'evidence': 'Only shell checks are supported'}])


class ProcessTests(unittest.TestCase):
    def setUp(self):
        base = ROOT / 'memory/.tmp/evals'
        base.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=base)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def script(self, name: str, body: str) -> tuple[str, ...]:
        path = self.root / name
        path.write_text(textwrap.dedent(body), encoding='utf-8')
        return (sys.executable, str(path))

    def test_run_process_reports_status_output_and_duration(self):
        result = run_process(self.script('ok.py', '''
            import sys
            print("out")
            print("err", file=sys.stderr)
            sys.exit(3)
        '''), cwd=self.root, timeout=30)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (3, 'out\n', 'err\n'))
        self.assertFalse(result.timed_out)
        self.assertGreaterEqual(result.duration_ms, 0)

    def test_timeout_kills_the_whole_process_group_and_leaves_nothing_behind(self):
        marker = self.root / 'leaked'
        command = self.script('slow.py', f'''
            import subprocess, sys, time
            subprocess.Popen([sys.executable, "-c",
                "import time,pathlib;time.sleep(1.2);pathlib.Path({str(marker)!r}).write_text('x')"])
            print("started", flush=True)
            time.sleep(30)
        ''')
        result = run_process(command, cwd=self.root, timeout=0.4)
        self.assertTrue(result.timed_out)
        self.assertLess(result.returncode, 0)
        time.sleep(1.6)
        self.assertFalse(marker.exists())

    def test_output_beyond_the_capture_limit_is_rejected(self):
        with self.assertRaises(CommandError) as error:
            run_process(self.script('loud.py', 'print("x" * 100000)'), cwd=self.root,
                        timeout=30, output_limit=32)
        self.assertEqual(error.exception.kind, 'output_limit')


class ParsingTests(unittest.TestCase):
    def parse(self, result: ProcessResult):
        return parse_opencode(result)

    def test_successful_stream_keeps_text_and_token_metrics(self):
        text, metrics = self.parse(ProcessResult(0, STREAM % 'done', '', 12))
        self.assertEqual(text, 'done')
        self.assertEqual(metrics, {'input_tokens': 5, 'output_tokens': 7, 'reasoning_tokens': 3,
                                   'cache_read_tokens': 11, 'cache_write_tokens': 2,
                                   'total_tokens': 28, 'requests': 1, 'cost': 0.25,
                                   'duration_ms': 12})

    def test_streamed_part_updates_are_not_duplicated(self):
        stream = '\n'.join((
            '{"type":"text","part":{"id":"p1","text":"Hel"}}',
            '{"type":"step_finish","part":{"id":"p2","tokens":{"input":5,"output":7},"cost":0.25}}',
            '{"type":"text","part":{"id":"p1","text":"Hello"}}',
            '{"type":"step_finish","part":{"id":"p2","tokens":{"input":5,"output":7},"cost":0.25}}',
            '{"type":"reasoning","part":{"id":"p3","text":"thinking"}}',
            '{"type":"text","part":{"id":"p1","text":"Hello world"}}',
        )) + '\n'
        text, metrics = self.parse(ProcessResult(0, stream, '', 5))
        self.assertEqual(text, 'Hello world')
        self.assertEqual(metrics, {'input_tokens': 5, 'output_tokens': 7, 'reasoning_tokens': 0,
                                   'cache_read_tokens': 0, 'cache_write_tokens': 0,
                                   'total_tokens': 12, 'requests': 1, 'cost': 0.25,
                                   'duration_ms': 5})

    def test_every_step_adds_one_request_and_its_tokens(self):
        steps = (
            {'input': 5, 'output': 7, 'reasoning': 1, 'cache': {'read': 2, 'write': 3}},
            {'input': 1, 'output': 2},
        )
        stream = ''.join(json.dumps({'type': 'step_finish',
                                     'part': {'id': f's{index}', 'tokens': tokens,
                                              'cost': 0.25 * index}}) + '\n'
                         for index, tokens in enumerate(steps, 1))
        text, metrics = self.parse(ProcessResult(0, stream, '', 9))
        self.assertEqual(text, '')
        self.assertEqual(metrics['requests'], 2, 'one finished step is one provider request')
        self.assertEqual(metrics['input_tokens'], 6)
        self.assertEqual(metrics['total_tokens'], 21, 'a step that omits a type contributes zero')
        self.assertEqual(metrics['cost'], 0.75)

    def test_malformed_and_empty_streams_are_distinguished(self):
        for stdout in ('not json\n', '', '{"type": 7}\n', '[]\n'):
            with self.subTest(stdout=stdout), self.assertRaises(CommandError) as error:
                self.parse(ProcessResult(0, stdout, '', 1))
            self.assertEqual(error.exception.kind, 'malformed_json')
        broken = ('{"type":"step_finish","part":{"tokens":{"input":-1}}}\n',
                  '{"type":"step_finish","part":{"tokens":{"input":5,"cache":{"read":"many"}}}}\n',
                  '{"type":"step_finish","part":{"tokens":{"input":5,"cache":7}}}\n',
                  '{"type":"step_finish","part":{"tokens":{"input":5},"cost":"free"}}\n')
        for stdout in broken:
            with self.subTest(stdout=stdout), self.assertRaises(CommandError) as error:
                self.parse(ProcessResult(0, stdout, '', 1))
            self.assertEqual(error.exception.kind, 'malformed_json')

    def test_an_exhausted_quota_is_its_own_symptom_and_a_throttle_is_not(self):
        cases = (
            ('{"type":"error","error":' + json.dumps(QUOTA_EVENT['error']) + '}\n', 'provider_quota'),
            ('{"type":"error","error":{"message":"Rate limit exceeded, retry after 30 s",'
             '"statusCode":429}}\n', 'command_failed'),
        )
        for stdout, kind in cases:
            with self.subTest(kind=kind), self.assertRaises(CommandError) as error:
                self.parse(ProcessResult(0, stdout, '', 1))
            self.assertEqual(error.exception.kind, kind)

    def test_quota_hold_keeps_the_provider_sentence_and_reads_its_stated_reset(self):
        details = checks.quota_hold(json.dumps(QUOTA_EVENT['error']))
        self.assertEqual(details['message'], QUOTA_SENTENCE)
        self.assertEqual(details['hint'], '2026-09-18 20:18:27')
        self.assertEqual(details['reset_timezone'], 'local',
                         'a zone-less provider clock is read on the local clock, never invented')
        self.assertEqual(datetime.fromisoformat(details['reset_at']).replace(tzinfo=None),
                         datetime(2026, 9, 18, 20, 18, 27))

        stated = checks.quota_hold('usage limit; reset at 2026-09-19T01:00:00+02:00')
        self.assertEqual((stated['reset_timezone'], stated['reset_at']),
                         ('stated', '2026-09-19T01:00:00+02:00'))

        unstated = checks.quota_hold('{"error":{"message":"Quota exceeded"}}')
        self.assertEqual(unstated['message'], 'Quota exceeded')
        self.assertEqual((unstated['hint'], unstated['reset_at'], unstated['reset_timezone']),
                         (None, None, None), 'a reset the provider never stated is never invented')

    def test_missing_model_and_unsupported_variant_are_distinguished(self):
        cases = (
            (1, 'Wrong model: openrouter/ghost is not available', '', 'missing_model'),
            (1, 'Unsupported variant fast for model openai/gpt', '', 'unsupported_variant'),
            (0, '', '{"type":"error","error":{"message":"Model openrouter/ghost not found"}}\n', 'missing_model'),
            (0, '', '{"type":"error","error":{"message":"invalid variant turbo"}}\n', 'unsupported_variant'),
        )
        for code, stderr, stdout, kind in cases:
            with self.subTest(stderr=stderr, stdout=stdout), self.assertRaises(CommandError) as error:
                self.parse(ProcessResult(code, stdout, stderr, 1))
            self.assertEqual(error.exception.kind, kind)
        with self.assertRaises(CommandError) as error:
            self.parse(ProcessResult(1, '', 'boom', 1))
        self.assertEqual(error.exception.kind, 'command_failed')
        with self.assertRaises(CommandError) as error:
            self.parse(ProcessResult(-9, 'partial', '', 40, timed_out=True))
        self.assertEqual(error.exception.kind, 'timeout')


class ScorecardTests(unittest.TestCase):
    def setUp(self):
        base = ROOT / 'memory/.tmp/evals'
        base.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=base)
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name)
        (self.workspace / 'orders.py').write_text('ORDERS = []\n', encoding='utf-8')
        self.rubric = {'criteria': [{'id': 'structure'}, {'id': 'tests'}]}

    def scorecard(self, **overrides) -> dict:
        value = {'criteria': [
            {'id': 'structure', 'score': 4, 'evidence': [{'file': 'orders.py', 'line': 1, 'description': 'module'}]},
            {'id': 'tests', 'score': 2, 'evidence': [{'file': 'orders.py', 'description': 'no tests'}]},
        ], 'summary': 'solid'}
        value.update(overrides)
        return value

    def test_valid_scorecard_is_normalized_to_zero_through_four(self):
        result = normalize_scorecard(self.scorecard(), self.rubric, self.workspace)
        self.assertEqual(result['score'], 3)
        self.assertEqual([row['id'] for row in result['criteria']], ['structure', 'tests'])

    def test_invalid_scorecards_are_rejected_rather_than_scored(self):
        cases = (
            (self.scorecard(criteria=[]), 'nonempty'),
            (self.scorecard(criteria=[dict(self.scorecard()['criteria'][0], score=5)]), '0 through 4'),
            (self.scorecard(criteria=[dict(self.scorecard()['criteria'][0], score=None)]), '0 through 4'),
            (self.scorecard(criteria=[dict(self.scorecard()['criteria'][0], evidence=[])]), 'file evidence'),
            (self.scorecard(criteria=[dict(self.scorecard()['criteria'][0],
                                           evidence=[{'file': '../outside.py', 'description': 'x'}])]), 'confined'),
            (self.scorecard(criteria=[dict(self.scorecard()['criteria'][0],
                                           evidence=[{'file': 'missing.py', 'description': 'x'}])]),
             'does not exist: missing.py'),
            (self.scorecard(criteria=[self.scorecard()['criteria'][0]]), 'fixed rubric'),
            (self.scorecard(criteria=[dict(self.scorecard()['criteria'][0], id='extra')]), 'fixed rubric'),
        )
        for value, message in cases:
            with self.subTest(value=value), self.assertRaisesRegex(CommandError, message):
                normalize_scorecard(value, self.rubric, self.workspace)


class FallbackTests(unittest.TestCase):
    """The declared judge fallback: resolved from the record, never invented."""

    def setUp(self):
        base = ROOT / 'memory/.tmp/evals'
        base.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=base)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.providers = self.root / 'evals/knowledge/providers'
        self.providers.mkdir(parents=True)
        self.primary = profile('judge') | {'fallback': 'deepseek-v4.1-high'}
        self.write('glm-5.3-flash-max', self.primary)
        self.write('deepseek-v4.1-high', profile('judge'))

    def write(self, alias: str, data: dict) -> None:
        (self.providers / f'{alias}.json').write_text(json.dumps(data), encoding='utf-8')

    def test_a_declared_fallback_resolves_to_its_verified_judge_profile(self):
        alias, resolved, problem = resolve_fallback(self.root, self.primary, 'glm-5.3-flash-max')

        self.assertEqual((alias, problem), ('deepseek-v4.1-high', None))
        self.assertEqual(resolved, profile('judge'))

    def test_a_profile_without_a_declaration_has_no_fallback(self):
        self.assertEqual(resolve_fallback(self.root, profile('judge'), 'judge'), (None, None, None))

    def test_a_self_referential_declaration_is_reported(self):
        alias, resolved, problem = resolve_fallback(self.root, {'fallback': 'judge'}, 'judge')

        self.assertEqual((alias, resolved), ('judge', None))
        self.assertIn('declares itself', problem)

    def test_a_missing_or_unverified_fallback_is_reported(self):
        alias, resolved, problem = resolve_fallback(self.root, {'fallback': 'ghost'}, 'primary')

        self.assertEqual((alias, resolved), ('ghost', None))
        self.assertIn("the declared judge fallback 'ghost' is unusable", problem)

        self.write('unverified', profile('judge') | {'human_selected': False})
        _, resolved, problem = resolve_fallback(self.root, {'fallback': 'unverified'}, 'primary')
        self.assertIsNone(resolved)
        self.assertIn('human model selection', problem)

    def test_a_fallback_that_is_not_a_judge_profile_is_reported(self):
        self.write('subject-only', profile('subject'))
        alias, resolved, problem = resolve_fallback(self.root, {'fallback': 'subject-only'}, 'primary')

        self.assertEqual((alias, resolved), ('subject-only', None))
        self.assertIn('does not match the requested role', problem)


class ExecuteTests(unittest.TestCase):
    def setUp(self):
        base = ROOT / 'memory/.tmp/evals'
        base.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=base)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'repo'
        repository(self.root)

    def script(self, name: str, body: str) -> tuple[str, ...]:
        path = Path(self.temp.name) / name
        path.write_text(textwrap.dedent(body), encoding='utf-8')
        return (sys.executable, str(path))

    def request(self, probe: dict | None = None, run: str = 'run-1', **overrides) -> RunRequest:
        if probe is not None:
            (self.root / 'evals/tasks/demo/task.json').write_text(json.dumps(probe), encoding='utf-8')
        values = {
            'task_id': 'demo', 'include': (6, 7, 9), 'exclude': (), 'selection': SELECTION,
            'subject_profile': 'subject', 'judge_profile': 'judge',
            'workdir': Path(self.temp.name) / 'runs' / run, 'run_id': run, 'repo_root': self.root,
            'source_commit': 'abc123', 'knowledge_revision': 'deadbeef',
        }
        values.update(overrides)
        return RunRequest(**values)

    def run_experiment(self, request: RunRequest, isolation_failure: bool = False) -> tuple[dict, str, Path]:
        """Run the experiment with the check stage routed through a chosen seam.

        By default the boundary executes the command directly, as a working
        sandbox does. ``isolation_failure`` injects the failure a host without
        user namespaces produces, so these tests never depend on what this host
        happens to support. ``checks`` and ``execute`` each hold their own
        reference to the boundary, and a subject that cannot start must fail on
        the same one the checks do.
        """
        directory = Path(self.temp.name) / 'artifacts' / request.run_id
        stream = io.StringIO()
        if isolation_failure:
            failure = checks.IsolationError(
                'Bubblewrap could not establish isolation: bwrap: setting up uid map: Permission denied')
            patch = contextlib.ExitStack()
            patch.enter_context(mock.patch.object(checks, 'run_isolated', side_effect=failure))
            patch.enter_context(mock.patch.object(execute, 'run_isolated', side_effect=failure))
        else:
            patch = mock.patch.object(checks, 'run_isolated', self._direct)
        with patch, contextlib.redirect_stdout(stream):
            manifest = execute.execute_experiment(request, directory)
        return manifest, stream.getvalue(), directory

    @staticmethod
    def _direct(command, workspace, *, timeout, role='check', readonly=False):
        """Test double for the isolation boundary, itself proven fail-closed above."""
        return run_process(command, cwd=workspace, timeout=timeout)

    def judge_script(self, payload: dict, name: str = 'judge.py') -> tuple[str, ...]:
        target = Path(self.temp.name) / 'scorecard.json'
        target.write_text(json.dumps(payload), encoding='utf-8')
        return self.script(name, f'''
            import json
            payload = open({str(target)!r}, encoding="utf-8").read()
            print(json.dumps({{"type": "text", "part": {{"text": payload}}}}))
            print(json.dumps({{"type": "step_finish",
                               "part": {{"tokens": {{"input": 3, "output": 4}}, "cost": 0.5}}}}))
        ''')

    def valid_scorecard(self) -> dict:
        return {'criteria': [
            {'id': 'structure', 'score': 4, 'evidence': [{'file': 'orders.py', 'line': 1, 'description': 'module'}]},
            {'id': 'tests', 'score': 2, 'evidence': [{'file': 'orders.py', 'description': 'no tests'}]},
        ], 'summary': 'solid'}

    def test_successful_run_writes_schema_shaped_manifest_report_and_patch(self):
        subject = self.script('subject.py', '''
            import json, pathlib
            pathlib.Path("service.py").write_text("def create_order():\\n    return {}\\n")
            print(json.dumps({"type": "text", "part": {"text": "implemented"}}))
            print(json.dumps({"type": "step_finish",
                              "part": {"tokens": {"input": 11, "output": 22}, "cost": 0.75}}))
        ''')
        manifest, printed, directory = self.run_experiment(self.request(
            subject_command=subject, judge_command=self.judge_script(self.valid_scorecard())))

        self.assertEqual(manifest['status'], 'success')
        self.assertEqual([attempt['action'] for attempt in manifest['attempts']],
                         ['materialize', 'subject', 'checks', 'judge'])
        self.assertTrue(all(attempt['result'] == 'ok' for attempt in manifest['attempts']))
        self.assertEqual(manifest['judge_score'], 3)
        self.assertEqual(manifest['model'], {'provider': 'fake', 'model': 'fake-model', 'variant': None})
        self.assertEqual(manifest['catalog_version'], '1.3.0')
        self.assertEqual(manifest['harness_hashes'].keys(), set(SELECTION.harness_ids))
        metrics = manifest['metrics']
        self.assertEqual({key: value for key, value in metrics['subject'].items() if key != 'duration_ms'},
                         {'input_tokens': 11, 'output_tokens': 22, 'reasoning_tokens': 0,
                          'cache_read_tokens': 0, 'cache_write_tokens': 0, 'total_tokens': 33,
                          'requests': 1, 'cost': 0.75})
        self.assertEqual(metrics['judge']['total_tokens'], 7)
        totals = metrics['totals']
        self.assertEqual((totals['input_tokens'], totals['output_tokens'], totals['total_tokens'],
                          totals['requests'], totals['cost']), (14, 26, 40, 2, 1.25))
        self.assertGreater(totals['duration_ms'], 0, 'the totals carry the time both roles spent')
        self.assertEqual(metrics['code']['patch'],
                         {'lines_added': 2, 'lines_removed': 0, 'python_modules': 1})
        self.assertGreaterEqual(metrics['code']['workspace']['python_modules'], 1)
        self.assertEqual(metrics['checks'], {'pass': 1, 'fail': 0, 'error': 0})
        self.assertTrue(manifest['started_at'] and manifest['finished_at'])
        self.assertEqual(printed.strip(), f'HARNESS_EVAL_ARTIFACT={directory}')

        stored = read_manifest(directory)
        self.assertEqual(stored['status'], 'success')
        marker = json.loads((directory / 'status.json').read_text(encoding='utf-8'))
        self.assertEqual(marker['status'], 'success')
        self.assertEqual(marker['metrics'], stored['metrics'], 'the marker carries the run metrics')
        report = (directory / 'report.md').read_text(encoding='utf-8')
        self.assertIn('structure: 4', report)
        self.assertIn('`orders.py:1`', report)
        patch = (directory / 'result.patch').read_text(encoding='utf-8')
        self.assertIn('diff --git a/service.py b/service.py', patch)
        self.assertIn('+def create_order():', patch)
        for payload in (json.dumps(stored), report, patch):
            self.assertNotIn('/home/', payload)
        from evals.core.validate import validate_manifest
        self.assertEqual(validate_manifest(stored), [])

    def test_failed_check_is_recorded_with_evidence_and_fails_the_run(self):
        subject = self.script('subject.py', '''
            import json
            print(json.dumps({"type": "text", "part": {"text": "did nothing"}}))
        ''')
        probe = task(checks=[{'id': 'pytest', 'kind': 'shell',
                              'command': ['/bin/sh', '-c', 'echo noise; echo cache > check-cache.txt; exit 1']}])
        manifest, _, directory = self.run_experiment(self.request(
            probe, subject_command=subject, judge_command=self.judge_script(self.valid_scorecard())))
        self.assertEqual(manifest['status'], 'failed')
        self.assertEqual(manifest['checks'], [{'id': 'pytest', 'status': 'fail', 'evidence': 'noise'}])
        self.assertEqual(manifest['metrics']['checks'], {'pass': 0, 'fail': 1, 'error': 0})
        self.assertEqual([attempt['result'] for attempt in manifest['attempts']], ['ok', 'ok', 'fail', 'ok'])
        self.assertEqual(read_manifest(directory)['status'], 'failed')
        # Check-time side effects are captured before checks run, never in the patch.
        self.assertEqual((directory / 'result.patch').read_text(encoding='utf-8'), '')
        self.assertTrue((Path(self.temp.name) / 'runs/run-1/workspace/check-cache.txt').is_file())

    def test_sound_fixture_expectations_run_before_the_subject(self):
        probe = task(checks=[
            {'id': 'marker-required', 'kind': 'shell',
             'command': ['/bin/sh', '-c', 'test -f marker.txt'], 'on_fixture': 'fail'},
            {'id': 'clean-base', 'kind': 'shell', 'command': ['/bin/sh', '-c', 'exit 0'], 'on_fixture': 'pass'},
            {'id': 'post-subject', 'kind': 'shell', 'command': ['/bin/sh', '-c', 'exit 0']},
        ])
        subject = self.script('marker.py', '''
            import json, pathlib
            pathlib.Path("marker.txt").write_text("done")
            print(json.dumps({"type": "text", "part": {"text": "ok"}}))
        ''')
        manifest, _, _ = self.run_experiment(self.request(
            probe, subject_command=subject, judge_command=self.judge_script(self.valid_scorecard())))
        self.assertEqual(manifest['status'], 'success')
        self.assertEqual([attempt['action'] for attempt in manifest['attempts']],
                         ['materialize', 'fixture_checks', 'subject', 'checks', 'judge'])
        self.assertTrue(all(attempt['result'] == 'ok' for attempt in manifest['attempts']))

    def test_broken_probe_fails_closed_before_the_subject_runs(self):
        subject = self.script('marker.py', '''
            import pathlib
            pathlib.Path("subject-ran.txt").write_text("ran")
        ''')
        probe = task(checks=[{'id': 'self-contradictory', 'kind': 'shell',
                              'command': ['/bin/sh', '-c', 'exit 1'], 'on_fixture': 'pass'}])
        manifest, _, directory = self.run_experiment(self.request(
            probe, subject_command=subject, judge_command=self.judge_script(self.valid_scorecard())))
        self.assertEqual(manifest['status'], 'error')
        self.assertEqual([attempt['action'] for attempt in manifest['attempts']], ['materialize', 'fixture_checks'])
        self.assertEqual(manifest['attempts'][1]['result'], 'fixture_self_check')
        report = (directory / 'report.md').read_text(encoding='utf-8')
        self.assertIn('self-check violated', report)
        self.assertIn('self-contradictory', report)
        self.assertFalse((Path(self.temp.name) / 'runs/run-1/workspace/subject-ran.txt').exists())
        self.assertIsNone(manifest['judge_score'])
        self.assertIn('fixture_self_check', (directory / 'report.md').read_text(encoding='utf-8'))
        self.assertEqual(read_manifest(directory)['status'], 'error')

    def test_subject_timeout_stops_the_run_and_still_writes_artifacts(self):
        subject = self.script('hang.py', 'import time; time.sleep(30)')
        manifest, _, directory = self.run_experiment(self.request(
            task(subject_timeout_seconds=0.3), subject_command=subject,
            judge_command=self.judge_script(self.valid_scorecard())))
        self.assertEqual(manifest['status'], 'timeout')
        self.assertEqual(manifest['attempts'][1]['result'], 'timeout')
        self.assertNotIn('judge', [attempt['action'] for attempt in manifest['attempts']])
        self.assertIsNone(manifest['judge_score'])
        self.assertIn('timeout', (directory / 'report.md').read_text(encoding='utf-8'))
        self.assertEqual((directory / 'result.patch').read_text(encoding='utf-8'), '')

    def test_malformed_json_missing_model_and_bad_variant_are_distinguished(self):
        cases = (
            (('print("not json")'), 'malformed_json'),
            (('import sys; sys.stderr.write("Model fake/ghost not found\\n"); sys.exit(1)'), 'missing_model'),
            (('import sys; sys.stderr.write("Unsupported variant turbo\\n"); sys.exit(1)'), 'unsupported_variant'),
        )
        for index, (body, kind) in enumerate(cases):
            with self.subTest(kind=kind):
                manifest, _, directory = self.run_experiment(self.request(
                    run=f'case-{index}', subject_command=self.script(f'fake-{index}.py', body),
                    judge_command=self.judge_script(self.valid_scorecard())))
                self.assertEqual(manifest['status'], 'error')
                self.assertEqual(manifest['attempts'][1]['result'], kind)
                self.assertEqual(read_manifest(directory)['status'], 'error')
                self.assertIn(kind, (directory / 'report.md').read_text(encoding='utf-8'))

    def test_missing_isolation_fails_closed_before_any_subject_runs(self):
        manifest, _, directory = self.run_experiment(self.request(), isolation_failure=True)
        self.assertEqual(manifest['status'], 'error')
        self.assertEqual([attempt['action'] for attempt in manifest['attempts']], ['materialize', 'subject'])
        self.assertEqual(manifest['attempts'][0]['result'], 'ok')
        self.assertEqual(manifest['attempts'][1]['result'], 'isolation_error')
        self.assertRegex((directory / 'report.md').read_text(encoding='utf-8'), '(?i)bubblewrap|isolat')
        self.assertEqual(read_manifest(directory)['status'], 'error')

    def test_isolated_checks_fail_closed_and_keep_sanitized_evidence(self):
        subject = self.script('subject.py', '''
            import json
            print(json.dumps({"type": "text", "part": {"text": "ok"}}))
        ''')
        manifest, _, directory = self.run_experiment(self.request(
            subject_command=subject, judge_command=self.judge_script(self.valid_scorecard())),
            isolation_failure=True)
        self.assertEqual(manifest['status'], 'error')
        self.assertEqual(manifest['checks'][0]['id'], 'smoke')
        self.assertEqual(manifest['checks'][0]['status'], 'error')
        self.assertRegex(manifest['checks'][0]['evidence'], 'bwrap|bubblewrap')
        self.assertNotIn('judge', [attempt['action'] for attempt in manifest['attempts']])
        self.assertEqual(read_manifest(directory)['checks'], manifest['checks'])

    def test_invalid_judge_scorecard_degrades_to_a_fallback_report(self):
        subject = self.script('subject.py', '''
            import json
            print(json.dumps({"type": "text", "part": {"text": "ok"}}))
        ''')
        for index, payload in enumerate(({'criteria': [], 'summary': 'x'},
                                         self.valid_scorecard() | {'criteria': [
                                             dict(self.valid_scorecard()['criteria'][0], score=9)]})):
            with self.subTest(payload=payload):
                manifest, _, directory = self.run_experiment(self.request(
                    run=f'judge-bad-{index}', subject_command=subject,
                    judge_command=self.judge_script(payload, f'bad-judge-{index}.py')))
                self.assertEqual(manifest['status'], 'error')
                self.assertIsNone(manifest['judge_score'])
                self.assertEqual(manifest['attempts'][3]['result'], 'invalid_scorecard')
                report = (directory / 'report.md').read_text(encoding='utf-8')
                self.assertIn('judge invalid_scorecard', report)
                self.assertIn('smoke: pass', report)

    def sequence_judge(self, lines: list[str], name: str = 'sequence-judge') -> tuple[str, ...]:
        """A judge that prints the next scripted stdout line verbatim and records each prompt.

        Lines are the OpenCode event stream, so a scripted answer can be a text
        event, an error event, or anything else the CLI really emits.
        """
        scripted = Path(self.temp.name) / f'{name}-replies.json'
        scripted.write_text(json.dumps(lines), encoding='utf-8')
        calls = Path(self.temp.name) / f'{name}-calls.txt'
        prompts = Path(self.temp.name) / f'{name}-prompts.txt'
        return self.script(f'{name}.py', f'''
            import json, pathlib, sys
            scripted = json.loads(pathlib.Path({str(scripted)!r}).read_text(encoding="utf-8"))
            counter = pathlib.Path({str(calls)!r})
            index = int(counter.read_text(encoding="utf-8")) if counter.exists() else 0
            counter.write_text(str(index + 1), encoding="utf-8")
            with open({str(prompts)!r}, "a", encoding="utf-8") as handle:
                handle.write("=== call ===\\n" + sys.argv[-1] + "\\n")
            print(scripted[min(index, len(scripted) - 1)])
        ''')

    def judge_history(self, name: str = 'sequence-judge') -> tuple[int, list[str]]:
        calls = Path(self.temp.name) / f'{name}-calls.txt'
        prompts = Path(self.temp.name) / f'{name}-prompts.txt'
        count = int(calls.read_text(encoding='utf-8')) if calls.exists() else 0
        text = prompts.read_text(encoding='utf-8') if prompts.exists() else ''
        return count, [block for block in text.split('=== call ===\n') if block.strip()]

    def event_judge(self, event: dict, name: str = 'event-judge') -> tuple[str, ...]:
        """A judge whose single answer is one raw OpenCode event, as the CLI emits it."""
        payload = Path(self.temp.name) / f'{name}.json'
        payload.write_text(json.dumps(event), encoding='utf-8')
        return self.script(f'{name}.py', f'''
            print(open({str(payload)!r}, encoding="utf-8").read().strip())
        ''')

    def text_event(self, text: str) -> str:
        """One assistant text event, as the CLI streams it."""
        return json.dumps({'type': 'text', 'part': {'text': text}})

    def declare_judge_fallback(self, alias: str = 'judge-fallback', *, record: bool = True) -> None:
        """Name a second verified judge profile as the fallback of the judge profile."""
        providers = self.root / 'evals/knowledge/providers'
        if record:
            fallback = profile('judge') | {'model': 'fallback-model'}
            fallback['verification'] = {**fallback['verification'], 'model': 'fallback-model'}
            (providers / f'{alias}.json').write_text(json.dumps(fallback), encoding='utf-8')
        primary = json.loads((providers / 'judge.json').read_text(encoding='utf-8'))
        (providers / 'judge.json').write_text(json.dumps(primary | {'fallback': alias}), encoding='utf-8')

    def test_one_rejected_scorecard_is_asked_again_with_an_explicit_instruction(self):
        subject = self.script('subject.py', '''
            import json
            print(json.dumps({"type": "text", "part": {"text": "ok"}}))
        ''')
        judge = self.sequence_judge([self.text_event('The code looks solid to me, honestly.'),
                                     self.text_event(json.dumps(self.valid_scorecard()))])
        manifest, _, directory = self.run_experiment(self.request(
            subject_command=subject, judge_command=judge))

        self.assertEqual(manifest['status'], 'success')
        self.assertEqual(manifest['judge_score'], 3)
        self.assertEqual(manifest['metrics']['judge']['attempts'], 2)
        calls, prompts = self.judge_history()
        self.assertEqual(calls, 2)
        self.assertIn('Only a JSON object', prompts[-1], 'the retry says what shape is accepted')
        self.assertNotIn('Only a JSON object', prompts[0])
        self.assertEqual(manifest['artifacts']['judge_response'], 'judge-response.txt')
        kept = (directory / 'judge-response.txt').read_text(encoding='utf-8')
        self.assertIn('The code looks solid to me, honestly.', kept)
        self.assertIn('"summary": "solid"', kept)

    def test_a_judge_that_keeps_refusing_json_is_rejected_after_one_retry(self):
        subject = self.script('subject.py', '''
            import json
            print(json.dumps({"type": "text", "part": {"text": "ok"}}))
        ''')
        judge = self.sequence_judge([self.text_event('the code is fine'), self.text_event('still prose, sorry')])
        manifest, _, directory = self.run_experiment(self.request(
            run='judge-prose', subject_command=subject, judge_command=judge))

        self.assertEqual(manifest['status'], 'error')
        self.assertIsNone(manifest['judge_score'])
        self.assertEqual(manifest['attempts'][3]['result'], 'malformed_json')
        self.assertEqual(self.judge_history()[0], 2, 'exactly one retry, never a loop')
        self.assertIn('still prose, sorry', (directory / 'judge-response.txt').read_text(encoding='utf-8'))
        self.assertIn('judge malformed_json', (directory / 'report.md').read_text(encoding='utf-8'))

    def test_an_exhausted_provider_quota_ends_the_run_with_the_provider_words(self):
        # The real shape: the deterministic checks had already failed, and the
        # judge then hit the provider quota — an error, not a grade.
        probe = task(checks=[{'id': 'smoke', 'kind': 'shell', 'command': ['/bin/sh', '-c', 'exit 1']}])
        subject = self.script('subject.py', '''
            import json
            print(json.dumps({"type": "text", "part": {"text": "ok"}}))
        ''')
        manifest, _, directory = self.run_experiment(self.request(
            probe, run='judge-quota', subject_command=subject, judge_command=self.event_judge(QUOTA_EVENT)))

        self.assertEqual(manifest['status'], 'error')
        self.assertEqual(manifest['attempts'][3]['result'], 'provider_quota')
        self.assertEqual(manifest['checks'], [{'id': 'smoke', 'status': 'fail', 'evidence': 'Exit status: 1'}])
        self.assertEqual(manifest['artifacts']['provider_quota'], 'provider-quota.json')
        report = (directory / 'report.md').read_text(encoding='utf-8')
        self.assertIn(QUOTA_SENTENCE, report)
        self.assertNotIn('statusCode', report, 'the report carries the sentence, not the raw payload')
        payload = json.loads((directory / 'provider-quota.json').read_text(encoding='utf-8'))
        self.assertEqual((payload['role'], payload['provider']), ('judge', 'fake'))
        self.assertEqual((payload['provider_said'], payload['reset_hint']), (QUOTA_SENTENCE, '2026-09-18 20:18:27'))
        from evals.core.validate import validate_manifest
        self.assertEqual(validate_manifest(read_manifest(directory)), [])

    def test_a_provider_quota_is_judged_by_the_declared_fallback_profile(self):
        self.declare_judge_fallback()
        subject = self.script('subject.py', '''
            import json
            print(json.dumps({"type": "text", "part": {"text": "ok"}}))
        ''')
        judge = self.sequence_judge([json.dumps(QUOTA_EVENT),
                                     json.dumps({'type': 'text',
                                                 'part': {'text': json.dumps(self.valid_scorecard())}})])
        manifest, _, directory = self.run_experiment(self.request(
            run='judge-quota-fallback', subject_command=subject, judge_command=judge))

        self.assertEqual(manifest['status'], 'success')
        self.assertEqual(manifest['judge_score'], 3)
        self.assertEqual(manifest['judge_profile']['model'], 'fallback-model')
        self.assertEqual(manifest['metrics']['judge_fallback'],
                         {'profile': 'judge-fallback', 'reason': 'provider_quota', 'primary': 'judge'})
        self.assertEqual([(attempt['action'], attempt['result']) for attempt in manifest['attempts']],
                         [('materialize', 'ok'), ('subject', 'ok'), ('checks', 'ok'),
                          ('judge', 'provider_quota'), ('judge_fallback', 'ok')])
        report = (directory / 'report.md').read_text(encoding='utf-8')
        self.assertIn('Judged by the fallback profile `judge-fallback`', report)
        self.assertIn(QUOTA_SENTENCE, report)
        payload = json.loads((directory / 'provider-quota.json').read_text(encoding='utf-8'))
        self.assertEqual(payload['provider'], 'fake', 'the profile that actually hit the quota is recorded')
        from evals.core.validate import validate_manifest
        self.assertEqual(validate_manifest(read_manifest(directory)), [])

    def test_a_declared_fallback_that_cannot_be_loaded_keeps_the_quota_outcome(self):
        self.declare_judge_fallback('ghost-judge', record=False)
        subject = self.script('subject.py', '''
            import json
            print(json.dumps({"type": "text", "part": {"text": "ok"}}))
        ''')
        judge = self.sequence_judge([json.dumps(QUOTA_EVENT)])
        manifest, _, directory = self.run_experiment(self.request(
            run='judge-quota-ghost', subject_command=subject, judge_command=judge))

        self.assertEqual(manifest['status'], 'error')
        self.assertEqual(manifest['attempts'][3]['result'], 'provider_quota')
        self.assertEqual(self.judge_history()[0], 1, 'an unusable fallback is never used silently')
        report = (directory / 'report.md').read_text(encoding='utf-8')
        self.assertIn("the declared judge fallback 'ghost-judge' is unusable", report)

    def test_missing_task_or_unverified_profile_still_writes_terminal_artifacts(self):
        empty = Path(self.root)
        (empty / 'evals/tasks/demo/task.json').unlink()
        manifest, _, directory = self.run_experiment(self.request(judge_command=self.judge_script(self.valid_scorecard())))
        self.assertEqual(manifest['status'], 'error')
        self.assertEqual(manifest['task'], {'id': 'demo', 'hash': '', 'rubric_hash': ''})
        self.assertEqual(manifest['attempts'][0]['action'], 'task')
        self.assertEqual(sorted(path.name for path in directory.iterdir()),
                         ['manifest.json', 'report.md', 'result.patch', 'status.json'])

        repository(self.root)
        (self.root / 'evals/knowledge/providers/subject.json').write_text(
            json.dumps(profile('subject') | {'human_selected': False}), encoding='utf-8')
        manifest, _, directory = self.run_experiment(self.request(run='run-2'))
        self.assertEqual(manifest['status'], 'error')
        self.assertEqual(manifest['attempts'][0]['result'], 'invalid_task')
        self.assertIn('human model selection', (directory / 'report.md').read_text(encoding='utf-8'))
        self.assertEqual(manifest['subject_profile'], {})

    def test_patch_isolates_subject_changes_and_is_reproducible(self):
        subject = self.script('subject.py', '''
            import pathlib
            pathlib.Path("orders.py").write_text("ORDERS = [1]\\n")
            (pathlib.Path("notes") ).mkdir()
            pathlib.Path("notes/log.txt").write_text("done\\n")
        ''')
        manifest, _, directory = self.run_experiment(self.request(
            subject_command=subject, judge_command=self.judge_script(self.valid_scorecard())))
        patch = (directory / 'result.patch').read_text(encoding='utf-8')
        self.assertIn('-ORDERS = []', patch)
        self.assertIn('+ORDERS = [1]', patch)
        self.assertIn('diff --git a/notes/log.txt b/notes/log.txt', patch)
        self.assertIn('+done', patch)
        self.assertNotIn('AGENTS.md', patch)
        self.assertNotIn('.opencode', patch)
        workspace = Path(self.temp.name) / 'runs/run-1/workspace'
        baseline = Path(self.temp.name) / 'runs/run-1/baseline'
        self.assertEqual(execute.build_patch(baseline, workspace), patch)
        self.assertEqual(manifest['metrics']['patch_bytes'], len(patch.encode('utf-8')))

    def test_code_metrics_count_the_deliverable_and_the_patch(self):
        workspace = Path(self.temp.name) / 'code/workspace'
        (workspace / 'project/components').mkdir(parents=True)
        (workspace / 'project/orders.py').write_text('A = 1\nB = 2\n', encoding='utf-8')
        (workspace / 'project/components/entity.py').write_text('class Order:\n    pass\n', encoding='utf-8')
        (workspace / '.opencode/skills/review').mkdir(parents=True)
        (workspace / '.opencode/skills/review/skill.py').write_text('X = 1\n', encoding='utf-8')
        (workspace / '__pycache__').mkdir()
        (workspace / '__pycache__/orders.cpython-314.pyc.py').write_text('ignored\n', encoding='utf-8')
        patch = ('diff --git a/project/orders.py b/project/orders.py\n'
                 '--- a/project/orders.py\n'
                 '+++ b/project/orders.py\n'
                 '@@ -1,2 +1,2 @@\n'
                 '-A = 1\n'
                 '+A = 10\n'
                 ' B = 2\n'
                 'diff --git a/notes/readme.txt b/notes/readme.txt\n'
                 '--- a/notes/readme.txt\n'
                 '+++ b/notes/readme.txt\n'
                 '@@ -0,0 +1 @@\n'
                 '+done\n')
        self.assertEqual(execute.code_metrics(workspace, patch),
                         {'workspace': {'python_modules': 2, 'python_lines': 4},
                          'patch': {'lines_added': 2, 'lines_removed': 1, 'python_modules': 1}})


if __name__ == '__main__':
    unittest.main()
