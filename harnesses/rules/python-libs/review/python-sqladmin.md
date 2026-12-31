---
description: MUST USE for reviewing SQLAdmin authentication, exposed operations, and layer boundaries.
id: python-sqladmin
reviewer: code
---

# sqladmin admin panel — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-libs/python-sqladmin.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] The authenticated panel uses `sqladmin[auth]`, the application database engine, and an `AdminAuth` session backend.
- [ ] Each view declares list, detail, export, and form columns explicitly; secrets and server-managed values are not editable or exposed.
- [ ] Create/delete operations are disabled unless bypassing domain behavior is intentional; other unsafe CRUD goes through application boundaries.
- [ ] Admin routes, packages, and ORM imports match the dedicated `admin` layer contract in `layers.toml`.
- [ ] Operator credentials and session signing keys are required settings; e2e tests cover rejected login and authenticated list/detail pages.
