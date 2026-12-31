---
description: MUST USE for reviewing SQLAlchemy models, repositories, schema integrity, and query behavior.
id: python-sqlalchemy
reviewer: code
---

# SQLAlchemy ORM review — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-sqlalchemy/python-sqlalchemy.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Models use SQLAlchemy 2 typed mappings and the shared Base / TimeMixin; Postgres JSON columns use JSONB.
- [ ] Foreign-key deletion rules, enum names, association-table uniqueness, indexes, and array usage preserve the required schema semantics.
- [ ] Entity IDs use domain types and primary-key storage is explicitly compatible with those types, including BigInteger where required.
- [ ] Repositories own ORM-to-Entity mapping; SQLAlchemy objects and SQL do not cross into Entities or use cases.
- [ ] No generic repository was added for a single consumer, and repositories reuse the shared database adapter rather than creating sessions or engines.
- [ ] Queries avoid N+1 behavior through set-based access or eager loading, especially for list operations.
- [ ] New models have Polyfactory test factories; persisted tests use the shared database-session test fixture.
