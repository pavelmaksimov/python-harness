---
description: MUST USE for reviewing lazy dependency construction, proxy use, and override isolation.
id: python-di
reviewer: code
---

# LazyInit, Container — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-architecture/python-di.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Verify service instances are created lazily and infrastructure clients come from the dependency container rather than use cases.
- [ ] Check `Container()` is used at each point of use, with a local variable only when the same dependency is used more than once; domain code must not call it.
- [ ] For tests, confirm context-local overrides are cleaned up and process-wide overrides cannot overlap concurrent callers; verify the reset fixture covers singleton state.
- [ ] Confirm owned clients close before reset and loop-bound primitives are not carried into a later event loop.
