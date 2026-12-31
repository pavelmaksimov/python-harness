---
description: MUST USE for reviewing FastCRUD filters, bounded reads, transaction ownership, and entity mapping.
id: python-fastcrud
reviewer: code
---

# FastCRUD repository adapter review — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-fastcrud/python-fastcrud.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Routine reads choose the appropriate get, exists, count, or get_multi call and handle the documented result shape.
- [ ] Request-derived filters are limited to allowed columns and operators; every list has an explicit numeric limit.
- [ ] Joined or batched reads replace per-row lookup loops; aggregates and non-CRUD operations use SQLAlchemy directly.
- [ ] Writes inside a managed transaction pass commit=False; upsert() is not used in a shared unit of work.
- [ ] FastCRUD schemas are built inside repositories and selected results are mapped to Entities before returning.
- [ ] Sessions come from the database adapter and never enter Entities or use cases; repositories do not create engines or sessionmakers.
- [ ] Soft-deleted reads explicitly filter deleted rows, and hard deletion is intentional.
- [ ] The installed FastCRUD version's reference was checked for each changed call's signature and return type.
