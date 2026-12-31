---
description: MUST USE for reviewing pytest scenario clarity, test boundaries, fixture use, and suite placement.
id: python-tests
reviewer: tests
---

# Tests — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-tests/python-tests.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] `tests/conftest.py` and neighboring tests were considered before changing helpers or adding fixtures.
- [ ] Each test documents its cases, checks one behavior through a public entry point, and asserts observable results.
- [ ] Outcome-relevant values live in the test and pin only values owned by the unit under test (not inherited library defaults); fixtures provide shared environment/resources and explicit boundary doubles.
- [ ] Single-use auth or idempotency headers use per-call factory fixtures rather than static dicts.
- [ ] Multi-object selection tests cover >=2 objects and missing-ID handling; bulk status-filtered operations test mixed eligible and excluded records.
- [ ] Credential-bearing adapters have failing-path tests proving secrets do not leak into rendered traceback locals (`capture_locals=True`).
- [ ] Modular and e2e tests live in separate trees and files; modular tests do not depend on live external services or production credentials.
- [ ] Neither `unittest.mock.patch` nor `pytest-mock` (`mocker.patch`, `mocker.spy`, which `patch-linter` does not flag) is used; dependencies are substituted through the container.
- [ ] Shared HTTP fixtures are merged only when needed and match the client being tested.
- [ ] Companion catalog rules are used for factories, frozen time, and selected DB/Redis test infrastructure.
