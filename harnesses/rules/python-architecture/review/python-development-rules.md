---
description: MUST USE for reviewing resource lifecycles, concurrency bounds, and configurable Python logging.
id: python-development-rules
reviewer: code
---

# Python development rules — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-architecture/python-development-rules.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Confirm context managers release resources on both success and exception paths; preserve existing library-managed lifecycles.
- [ ] For constrained I/O, verify one shared semaphore per resource and event loop, a positive `SettingsValidator` limit, bounded task creation for large inputs, and no shared active database session.
- [ ] Verify semaphore construction and reset follow the owning event-loop lifecycle, and that dependent or order-sensitive work stays sequential.
- [ ] For named logger levels, trace the value to a descriptive `*_LOG_LEVEL` Settings field; use the root setting when no separate level is needed.
