---
description: MUST USE for reviewing factory definitions, explicit test data, and ORM factory requirements.
id: python-polyfactory
reviewer: tests
---

# Polyfactory — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-polyfactory/python-polyfactory.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] `polyfactory` is used for complex typed test data; scalar values and direct payload fragments remain inline.
- [ ] New typed models used in tests have factory classes in `tests/factories.py`, and scenario-specific overrides stay in the test.
- [ ] Factories are called directly in tests, not hidden in fixtures or `make_*` wrappers; fixture registration helpers are absent.
- [ ] Fixtures provide environment and resources, not generated payloads or model instances.
- [ ] The relevant companion reference is read only when needed; ORM factories are used only with the SQLAlchemy/database companion rules.
