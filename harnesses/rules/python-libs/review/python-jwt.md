---
description: MUST USE for reviewing JWT authentication boundaries, claim validation, password safety, and tests.
id: python-jwt
reviewer: code
---

# JWT authentication — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-libs/python-jwt.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Password and token helpers have no FastAPI or ORM imports; use cases own credential checks and policy; endpoints only map requests and safe results.
- [ ] Signing keys and trusted algorithms come from settings, are not exposed, and signing keys are provisioned as secrets.
- [ ] Decoding requires a valid signature, expiry, and non-empty string subject; invalid token values map to safe authentication errors.
- [ ] Login handles unknown users, wrong passwords, disabled accounts, hash upgrades, and bounded token expiry without leaking sensitive values.
- [ ] Async password hashing uses the project's bounded worker mechanism; form login includes `python-multipart` when used.
- [ ] Public-flow tests cover login and token failure cases, expiry uses frozen time, and `jwt`/`pwdlib` stay in the `libs` layer.
