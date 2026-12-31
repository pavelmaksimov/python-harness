---
description: MUST USE for reviewing Use Case ownership, scenario flow, and delegation to collaborators.
id: python-usecase
reviewer: code
---

# Use Case — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-architecture/python-usecase.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Read each changed Use Case top-to-bottom and identify its inputs, policy decisions, transaction boundary, collaborators, and returned outcome.
- [ ] Verify persistence, protocol parsing, retry arithmetic, state invariants, and client construction are delegated to their owning objects.
- [ ] Verify no branch in the Use Case re-derives a fact that Entity fields alone determine; such a comparison must be a method call on the Entity.
- [ ] Verify no Use Case maps an ORM row into an Entity itself; a `to_entity(...)` call means the repository does not return Entities yet, so the fix is an Entity-returning repository method, not a private helper in the Use Case.
- [ ] Check endpoints, handlers, or CLI entry points call the Use Case, while other components do not call it directly.
- [ ] Run the relevant scenario tests and confirm they assert observable outcomes at the appropriate boundary.
