---
description: MUST USE for reviewing database session ownership, transaction scope, and shutdown.
id: python-db-sessions
reviewer: code
---

# Database adapter review — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-db-sessions/python-db-sessions.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] One Database object owns the engine, sessionmaker, task-local session, transaction contexts, schema setup, and pool shutdown.
- [ ] Repositories use the adapter's session or transaction; use cases open the unit of work; Entities do not resolve the Container or open sessions.
- [ ] Nested writes join the active transaction, savepoints are explicit, and repositories never commit or close sessions directly.
- [ ] The adapter rejects cross-task reuse of an AsyncSession; concurrent operations do not inherit a live session.
- [ ] Database sessions and transactions are not held open across streaming generators or cancellable external I/O.
- [ ] Post-cancel DB cleanup writes run shielded (`anyio.CancelScope(shield=True)` in AnyIO/Starlette scopes, or `asyncio.shield(...)` on a fresh session in native `asyncio`).
- [ ] Concurrent quotas, idempotency keys, and job queues use atomic DB primitives (`UPDATE ... WHERE`, unique constraints, or `FOR UPDATE SKIP LOCKED`) rather than Python read-then-write checks.
- [ ] The DSN and pool settings come from Settings; optional schema becomes search_path; optional database use is checked before resolving the service.
- [ ] Application shutdown closes the database pool.
- [ ] Tests inject a Testcontainers database through Container.local, use one outer transaction, and roll it back.
