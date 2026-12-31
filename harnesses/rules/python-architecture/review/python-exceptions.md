---
description: MUST USE for reviewing application error ownership, adapter translation, and endpoint propagation.
id: python-exceptions
reviewer: code
---

# Exceptions — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-architecture/python-exceptions.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Trace each raised application or domain failure to an `AppError` subtype and verify ownership matches its reuse scope.
- [ ] Check adapters translate library errors, preserve retry matching only where required, and avoid retrying permanent failures or 4xx responses.
- [ ] Verify outbound HTTP status and transport failures map to the documented error types.
- [ ] Confirm exception attributes, `__str__` / `__repr__`, and HTTP error bodies do not expose credentials, raw upstream bodies, stack traces, or secret URLs.
- [ ] Confirm transport exceptions carrying path or query secrets suppress the original exception chain (`from None`).
- [ ] For HTTP-facing changes, inspect or run the relevant tests to confirm each error maps to the expected response and propagates without endpoint rewrapping.
