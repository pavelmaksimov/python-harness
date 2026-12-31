---
description: MUST USE for reviewing Python tooling choices against project configuration and code hygiene rules.
id: python-tooling
reviewer: code
---

# Python tooling — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-tooling/python-tooling.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Read the target `pyproject.toml` and verify formatter, linter, import-sorting, Python-version, and package-root choices come from that configuration.
- [ ] Confirm invoked Python and project tools use `uv run`, and that no parallel formatter, import sorter, or tool configuration was introduced.
- [ ] For logging changes, check `logger.exception` usage and absence of `extra=` against the rule (secret/payload redaction is checked in `python-logging`); for async changes, verify async locks and context managers use appropriate standard-library primitives.
- [ ] Inspect durable state, serialization, optional imports, and package exports against the documented conventions and existing project contract.
