---
description: MUST USE for reviewing Entity identity, invariant ownership, and domain-layer purity.
id: python-entity
reviewer: code
---

# Entity domain model — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-architecture/python-entity.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] For each Entity, identify its stable identity and verify equality uses identity rather than all fields; mutable Entities must remain unhashable.
- [ ] Name, for every Entity, at least one rule it decides from its own fields, and verify that rule is a method on it. An Entity whose whole API is its fields is a misplaced rule: either the method is missing, or the file should be a `schemas.py` projection.
- [ ] For every comparison of Entity fields outside `entities.py`, verify the Entity exposes that decision as a method instead of the caller re-deriving it.
- [ ] Trace invariant checks to construction and every public state change, and verify child Entities change only through their owner.
- [ ] Inspect imports and method arguments: Entities must not depend on frameworks, `Container`, ORM models, persistence sessions, repositories, or I/O clients.
- [ ] Verify the Repository hands back Entities from its read and write methods and that `to_entity` is called nowhere outside `repositories.py`; a mapping call in a Use Case means the repository is missing its Entity-returning variant, which is a defect, not a style choice.
- [ ] Run the configured layer check for the changed package and the relevant Entity behavior tests.
