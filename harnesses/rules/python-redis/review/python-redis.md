---
description: MUST USE for reviewing Redis or Valkey cache adapters, key construction, TTLs, failure modes, transactions, and serialization.
id: python-redis
reviewer: code
---

# Redis / Valkey cache adapter review — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-redis/python-redis.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] One adapter module owns client creation and transaction lifecycle.
- [ ] Cache client imports (`redis` / `valkey`) stay in cache repositories and adapters, never in entities or use cases.
- [ ] Cache setup reads connection settings from Settings (omitting logical DB when targeting Cluster/Valkey namespaces), skips cleanly when optional and unconfigured, and does not fail at import time.
- [ ] Every key includes the non-empty `Constants.REDIS_KEY_PREFIX` via `CacheRepository.key()`, the global prefix contains no static `{...}` cluster hash tag, and multi-key Cluster pipelines place hash tags only on the partitioning key in `key_template`.
- [ ] Services do not share raw cache keys across service boundaries.
- [ ] Cache stores only derived or explicitly ephemeral state, never the sole durable source of truth.
- [ ] Every cache write sets a positive `ttl`.
- [ ] Cache outage behavior is explicitly fail-open for read-through performance caches and fail-closed for security, replay, rate-limit, or single-use ticket gates.
- [ ] Repository values use domain key types and Pydantic schemas, serialized via `orjson` with `exclude_unset=True`.
- [ ] Writes and deletes use `redis_atransaction()` (or the Valkey equivalent) without manually calling `pipe.execute()`.
- [ ] The shared base repository and component subclass locations and names follow the stated convention.
- [ ] Tests use Testcontainers Redis/Valkey and isolate state with `flushdb` per test.
