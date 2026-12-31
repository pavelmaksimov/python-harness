---
description: MUST USE for reviewing retry safety, exception selection, bounds, and logging.
id: python-retry
reviewer: code
---

# Retries — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-libs/python-retry.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Retries use the shared helper and cover only transient, independently repeatable I/O.
- [ ] `max_attempts` is bounded and `retry_on_exception` uses an explicit transient-error allowlist unless broad retries are deliberate.
- [ ] Permanent errors, non-idempotent side effects, and programming failures are not retried accidentally.
- [ ] Callers do not duplicate the helper's retry or final-failure logs.
