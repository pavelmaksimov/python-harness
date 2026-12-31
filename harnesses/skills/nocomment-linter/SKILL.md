---
name: nocomment-linter
description: MUST USE for configuring nocomment-linter, removing comments or docstrings from production Python code, or diagnosing CMT/DOC findings; runs safe autofix after other task checks and leaves tests unscanned.
---

# nocomment-linter

Tool: [pavelmaksimov/nocomment-linter](https://github.com/pavelmaksimov/nocomment-linter)
(PyPI `nocomment-linter`, Python >= 3.11).
Skill and config template: take from this catalog
(`harnesses/skills/nocomment-linter/`), not from upstream.

Production Python code carries neither ordinary comments nor docstrings. Tests
may use both. The tool preserves interpreter, encoding, formatter, type-checker,
coverage, and `noqa` directives.

## Install

```bash
uvx nocomment-linter --help
# or: uv add --dev nocomment-linter
```

Merge sibling `PYPROJECT.toml` into repo-root `pyproject.toml`. Adapt
`tests/**` to the repository's detected test root. Add missing keys; preserve
existing values and resolve conflicting values through the approved install
plan.

## Run

After the other configured formatters and linters, run autofix against the
production package roots only:

```bash
uvx nocomment-linter --fix project
```

Use `uv run nocomment-linter` when the package is an installed development
dependency. Substitute the actual package roots. Never pass a test path, even
when the config also excludes it. Do not scan the repository root when the
production roots are known.

If autofix changes files, rerun the affected formatter and linters once. The
tool refuses to write a file when removal would make it fail to compile; report
any remaining finding instead of broadening the task.

## Findings

| Codes | Meaning |
|---|---|
| `CMT001`, `CMT002` | Standalone or inline ordinary comment |
| `DOC001`–`DOC004` | Module, class, function, or async-function docstring |

`check-docstrings = true` is required for this harness. Completion means the
autofix exits 0 on the affected production roots and test files remain
unchanged.
