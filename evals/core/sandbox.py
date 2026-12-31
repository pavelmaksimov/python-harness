"""Filesystem isolation and explicit OpenCode policy; never fall back to host execution."""
import json
from pathlib import Path
import shutil
import stat

from .selection import Selection


class IsolationError(RuntimeError):
    """The host cannot enforce the experiment's isolation requirements."""


_FORBIDDEN = {'.git', '.cursor', '.claude', 'TODO.md', 'auth.json', 'task.json'}
_DISCOVERY = {'AGENTS.md', 'CLAUDE.md', 'opencode.json', 'opencode.jsonc', '.opencode'}

# OpenCode keeps its provider credentials in this one file. The subject and judge
# roles mount it read-only so OpenCode can authenticate, and nothing else from the
# host home: no shell history, no config, no second secret. The harness never reads
# it; only the sandboxed OpenCode does.
AUTH_STORE = Path.home() / '.local/share/opencode/auth.json'


def credential_mounts() -> list[str]:
    """OpenCode's own credential store, and never anything else from the host home.

    The data directory is created for every open role so the subject's shell can mask
    it (see ``_SHELL``); the store itself is bound read-only only where this host
    keeps one, so a host without a store mounts nothing instead of an empty file.
    """
    mounts = ['--dir', '/run/xdg/data', '--dir', '/run/xdg/data/opencode']
    if AUTH_STORE.is_file():
        mounts += ['--ro-bind', str(AUTH_STORE), '/run/xdg/data/opencode/auth.json']
    return mounts


def safe_path(root: Path, relative: str) -> Path:
    """Resolve a repository/workspace path without traversing symlinks or secrets."""
    path = Path(relative)
    if path.is_absolute() or not path.parts or '..' in path.parts:
        raise ValueError('Expected a nonempty confined relative path')
    current = root
    for part in path.parts:
        if part in _FORBIDDEN or part.startswith('.env') or part == 'knowledge':
            raise ValueError(f'{part} is not an experiment input')
        current = current / part
        if current.is_symlink():
            raise ValueError('Symlinks are not permitted in experiment inputs')
    if not current.resolve().is_relative_to(root.resolve()):
        raise ValueError('Path escapes its root')
    return current


def _copy(source: Path, destination: Path, *, fixture: bool = False) -> None:
    if source.is_symlink():
        raise ValueError('Symlinks are not permitted in experiment inputs')
    if source.name in _FORBIDDEN or source.name.startswith('.env'):
        raise ValueError(f'{source.name} is not an experiment input')
    if fixture and source.name in _DISCOVERY:
        raise ValueError('Fixtures cannot supply agent instructions or configuration')
    mode = source.stat().st_mode
    if stat.S_ISDIR(mode):
        destination.mkdir(parents=True, exist_ok=True)
        for child in sorted(source.iterdir()):
            _copy(child, destination / child.name, fixture=fixture)
    elif stat.S_ISREG(mode):
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        destination.chmod(0o755 if mode & 0o111 else 0o644)
    else:
        raise ValueError('Only regular files and directories are experiment inputs')


def selected_entries(task: dict, selection: Selection) -> list[dict]:
    entries = []
    for entry in task.get('materialize', []):
        if not isinstance(entry, dict) or entry.get('kind') not in {'rule', 'skill', 'template'}:
            raise ValueError('Unknown materialize entry kind')
        identifier = entry.get('harness_id')
        if identifier is None:
            # Only a harness root directory implies its ID; nested files stay explicit.
            parts = Path(entry['from']).parts
            if len(parts) == 3 and parts[0] == 'harnesses':
                identifier = parts[2]
        if identifier is not None and identifier not in selection.harness_ids:
            continue
        entries.append(entry)
    return entries


def _rule_body(path: Path) -> str:
    text = path.read_text(encoding='utf-8')
    if text.startswith('---\n'):
        _, separator, body = text[4:].partition('\n---\n')
        if not separator:
            raise ValueError('Unterminated rule frontmatter')
        return body.strip()
    return text.strip()


# OpenCode 1.18.31 has no working "deny everything except these" form: a global
# `'*': 'deny'` disables the tools themselves, and per-tool `allow` entries under
# it do not bring them back — the subject ends up unable to read, edit or run
# anything. A plain `'deny'` string is what removes a tool from the session: a
# map such as `{'*': 'deny'}` keeps the tool and only gates its invocations.
#
# The policy denies no tool. The web tools (`webfetch`, `websearch`) are part of
# the subject's toolkit on purpose: the provider process needs the network to
# reach the model, so bwrap cannot withhold it from them, and the run treats web
# access as a capability the subject may use. The boundary that matters stays in
# the container: `bash` commands run without a network namespace and the
# credential directory is masked from them. The one gate the policy keeps is not
# a tool: `external_directory: "deny"` refuses every read outside `/workspace` —
# the credential store is mounted into the container for the provider, and with
# web access enabled a single leaked read could carry the token out.


def configuration(*, readonly: bool = False) -> dict:
    # The judge is read-only because of the method, not the boundary: it scores what
    # the subject left behind and never touches the workspace.
    #
    # `read` is spelled out as an allow on purpose. The pinned default asks for
    # `*.env`/`*.env.*` (and `opencode run` auto-rejects every ask it cannot put to a
    # human), and an experiment workspace never materializes a `.env` — ``safe_path``
    # and ``_copy`` refuse one as an input — so the gate could only block the subject
    # from reading back a file it wrote itself. External reads are denied
    # explicitly: `external_directory: "deny"` is the one gate the policy owns,
    # so the credential guard never depends on the pinned default.
    permissions = {
        'external_directory': 'deny',
        'read': 'allow',
        'edit': 'deny' if readonly else 'allow',
        'write': 'deny' if readonly else 'allow',
        'bash': 'deny' if readonly else 'allow',
    }
    return {
        '$schema': 'https://opencode.ai/config.json', 'permission': permissions,
        'share': 'disabled', 'autoupdate': False, 'plugin': [], 'mcp': {},
        'lsp': True, 'formatter': True,
        'experimental': {'openTelemetry': False},
        'instructions': ['/workspace/AGENTS.md'],
    }


# The read-only system surface every sandbox view shares: the OS tooling (OpenCode,
# python, git, bwrap itself) and the few /etc files dynamic linking and TLS resolve
# through. Both the outer sandbox and the subject's shell bind exactly this list, so
# a host directory — home, caches, the repository checkout, the credential store —
# can never enter a sandbox view by being reachable through a parent bind.
def _system_binds() -> list[str]:
    argv = []
    for system in ('/usr', '/bin', '/sbin', '/lib', '/lib64'):
        if Path(system).exists():
            argv += ['--ro-bind', system, system]
    for system in ('/etc/ssl', '/etc/resolv.conf', '/etc/hosts', '/etc/nsswitch.conf',
                   '/etc/ld.so.cache'):
        if Path(system).exists():
            argv += ['--ro-bind', system, system]
    return argv


# The subject's shell entry point in the sandbox path: one command per invocation,
# run through a real shell inside a fresh network namespace, with an empty
# environment and an explicit minimal system surface. The command list itself is not
# restricted — the permission policy owns which tools exist, this wrapper owns the
# boundary they run in. The wrapper binds the same system list the outer sandbox
# binds (baked in at materialize time) instead of the outer root: a host directory
# (home, caches, the repository checkout, the credential store) can never enter the
# command namespace by being reachable through a parent bind, even if the outer
# sandbox is later changed. The credential directory is masked on top.
_SHELL_TEMPLATE = r'''#!/usr/bin/python3
import os
import sys

if len(sys.argv) != 3 or sys.argv[1] not in ('-c', '-lc'):
    sys.exit('eval shell: only a single command is supported')
command = ['bwrap', '--die-with-parent', '--unshare-net',
    '--unshare-pid', '--new-session',
    # the same system surface the outer sandbox binds, baked in at materialize time
    *{system_binds},
    '--tmpfs', '/run/xdg/data',
    '--bind', '/workspace', '/workspace', '--tmpfs', '/tmp',
    '--proc', '/proc', '--dev', '/dev', '--clearenv', '--setenv', 'PATH', '/usr/local/bin:/usr/bin:/bin',
    '--setenv', 'HOME', '/tmp', '--setenv', 'UV_CACHE_DIR', '/tmp/uv-cache',
    '--setenv', 'GIT_CONFIG_NOSYSTEM', '1',
    '--setenv', 'GIT_CONFIG_GLOBAL', '/dev/null', '--chdir', '/workspace',
    '--', '/bin/sh', '-c', sys.argv[2]]
os.execvp(command[0], command)
'''
_SHELL = _SHELL_TEMPLATE.format(system_binds=repr(_system_binds()))


def materialize(repo_root: Path, task: dict, selection: Selection, workdir: Path) -> Path:
    """Copy only declared inputs into a new run directory, with separate trusted policy."""
    repo_root = repo_root.resolve()
    workdir = Path(workdir).absolute()
    if any(parent.is_symlink() for parent in (workdir, *workdir.parents)):
        raise ValueError('Run directory cannot traverse symlinks')
    workdir.mkdir(parents=True, exist_ok=True)
    if any(workdir.iterdir()):
        raise ValueError('Run workdir must be empty')
    workspace = workdir / 'workspace'
    workspace.mkdir()
    base = task.get('base_fixture', 'evals/_fixtures/base-project')
    source = safe_path(repo_root, base)
    if source.exists():
        _copy(source, workspace, fixture=True)
    elif 'base_fixture' in task:
        raise ValueError('Base fixture does not exist')
    if task.get('fixture'):
        _copy(safe_path(repo_root, task['fixture']), workspace, fixture=True)
    rules = []
    control = workdir / 'control'
    control.mkdir(mode=0o700)
    for role in ('subject', 'judge'):
        directory = control / role
        directory.mkdir()
        (directory / 'opencode.json').write_text(
            json.dumps(configuration(readonly=role == 'judge')), encoding='utf-8')
        (directory / 'skills').mkdir()
    for entry in selected_entries(task, selection):
        source = safe_path(repo_root, entry['from'])
        kind = entry['kind']
        destination = safe_path(workspace, entry['to'])
        if kind == 'rule':
            paths = sorted(source.glob('*.mdc')) if source.is_dir() else [source]
            if not paths:
                raise ValueError('Rule input contains no .mdc files')
            for path in paths:
                safe_path(repo_root, str(path.relative_to(repo_root)))
                if path.suffix != '.mdc':
                    raise ValueError('Rule inputs must be .mdc files')
                rules.append(_rule_body(path))
            if destination != workspace / 'AGENTS.md':
                if any(p in _DISCOVERY for p in destination.relative_to(workspace).parts):
                    raise ValueError('Rule destination overlaps protected configuration')
                _copy(source, destination)
        elif kind == 'skill':
            if not destination.is_relative_to(workspace / '.opencode/skills'):
                raise ValueError('Skills must be materialized under .opencode/skills')
            _copy(source, destination)
            # Also load the skill from the sandbox config dir, so project discovery
            # being disabled can never hide a selected skill from the subject.
            _copy(source, control / 'subject/skills' / destination.name)
        else:
            if any(p in _DISCOVERY for p in destination.relative_to(workspace).parts):
                raise ValueError('Template destination overlaps protected configuration')
            _copy(source, destination)
    (workspace / 'AGENTS.md').write_text('\n\n'.join(rules) + '\n', encoding='utf-8')
    (workspace / '.opencode/skills').mkdir(parents=True, exist_ok=True)
    shell = control / 'eval-shell'
    shell.write_text(_SHELL, encoding='utf-8')
    shell.chmod(0o755)
    # Snapshot the exact starting state so the final patch isolates subject work.
    _copy(workspace, workdir / 'baseline')
    return workspace


def opencode_command(profile: dict, prompt: str, *, variant: str | None = None) -> list[str]:
    """Exact provider/model/variant invocation; the variant is never inferred."""
    provider = profile['provider']
    model = profile['model']
    model_id = model if model.startswith(provider + '/') else provider + '/' + model
    command = ['opencode', 'run', '--pure', '--format', 'json', '--model', model_id]
    selected = profile.get('variant') if variant is None else variant
    if selected:
        command.extend(['--variant', selected])
    return command + ['--', prompt]


def isolated_command(command: list[str] | tuple[str, ...], workspace: Path, *,
                     role: str = 'check', readonly: bool = False) -> list[str]:
    """Construct a bwrap invocation. A missing/blocked bwrap is a hard error.

    OpenCode and uv must be installed under /usr (including /usr/local).
    Provider credentials come from OpenCode's own store, mounted read-only (see
    ``AUTH_STORE``), or from the inherited environment; no host HOME or config is
    mounted. Shell checks have neither network nor inherited credentials. The
    provider process retains networking, but its tools are governed by immutable
    policy.
    """
    if role not in {'check', 'subject', 'judge'}:
        raise ValueError('Unknown sandbox role')
    if not command or any(not isinstance(arg, str) for arg in command):
        raise ValueError('Command must be a nonempty argument list')
    argv = ['bwrap', '--die-with-parent', '--unshare-pid', '--unshare-ipc',
            '--unshare-uts', '--new-session', '--cap-drop', 'ALL']
    if role == 'check':
        argv += ['--unshare-net', '--clearenv']
    argv += _system_binds()
    argv += ['--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp',
             '--dir', '/run', '--dir', '/run/xdg',
             '--ro-bind' if readonly else '--bind', str(workspace), '/workspace',
             '--chdir', '/workspace', '--setenv', 'HOME', '/run/xdg',
             '--setenv', 'PATH', '/usr/local/bin:/usr/bin:/bin',
             '--setenv', 'XDG_CONFIG_HOME', '/run/xdg/config',
             '--setenv', 'XDG_DATA_HOME', '/run/xdg/data',
             '--setenv', 'XDG_CACHE_HOME', '/run/xdg/cache',
             '--setenv', 'XDG_STATE_HOME', '/run/xdg/state',
             '--setenv', 'GIT_CONFIG_NOSYSTEM', '1',
             '--setenv', 'GIT_CONFIG_GLOBAL', '/dev/null',
             '--setenv', 'UV_CACHE_DIR', '/tmp/uv-cache']
    if role != 'check':
        control = workspace.parent / 'control'
        # The materialized policy must be immutable, but OpenCode keeps a
        # `.gitignore` inside its own config directory, so that directory cannot be
        # a read-only bind. Mount a tmpfs that dies with the sandbox and bind this
        # role's policy files read-only into it; the other role's configuration is
        # never visible.
        argv += ['--tmpfs', '/control',
                 '--ro-bind', str(control / 'eval-shell'), '/control/eval-shell',
                 '--dir', f'/control/{role}',
                 '--ro-bind', str(control / role / 'opencode.json'), f'/control/{role}/opencode.json',
                 '--ro-bind', str(control / role / 'skills'), f'/control/{role}/skills']
        for protected in ('AGENTS.md', '.opencode', '.git'):
            path = workspace / protected
            if path.exists():
                argv += ['--ro-bind', str(path), '/workspace/' + protected]
        for key in ('OPENCODE_PERMISSION', 'OPENCODE_MODELS_URL', 'OPENCODE_MODELS_PATH',
                    'OTEL_EXPORTER_OTLP_ENDPOINT', 'OTEL_EXPORTER_OTLP_HEADERS',
                    'BASH_ENV', 'ENV', 'NODE_OPTIONS', 'BUN_OPTIONS', 'LD_PRELOAD',
                    'LD_LIBRARY_PATH'):
            argv += ['--unsetenv', key]
        config = f'/control/{role}'
        settings = {
            'OPENCODE_CONFIG_DIR': config, 'OPENCODE_CONFIG': config + '/opencode.json',
            'OPENCODE_CONFIG_CONTENT': json.dumps(configuration(readonly=readonly)),
            'OPENCODE_DISABLE_PROJECT_CONFIG': 'true', 'OPENCODE_DISABLE_AUTOUPDATE': 'true',
            'OPENCODE_DISABLE_MODELS_FETCH': 'true', 'OPENCODE_PURE': '1',
            'SHELL': '/control/eval-shell',
        }
        argv += ['--dir', '/run/xdg/config', '--dir', '/run/xdg/config/opencode',
                 '--dir', '/run/xdg/config/opencode/skills',
                 '--ro-bind', str(control / role / 'skills'), '/run/xdg/config/opencode/skills']
        argv += credential_mounts()
        for key, value in settings.items():
            argv += ['--setenv', key, value]
    return argv + ['--', *command]
