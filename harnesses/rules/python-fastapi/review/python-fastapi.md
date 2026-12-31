---
description: MUST USE for reviewing FastAPI endpoints, HTTP boundaries, error mapping, responses, and disconnect handling.
id: python-fastapi
reviewer: code
---

# FastAPI HTTP adapter review — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-fastapi/python-fastapi.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Endpoint modules live in components and routers are registered by the API app; endpoints resolve domain collaborators through Container and do not use FastAPI Depends for them.
- [ ] Production and entry-script uvicorn runs use uvloop; log levels are configured through Settings when they differ from root.
- [ ] Responses follow the project JSON serialization contract (direct Pydantic serialization on FastAPI >= 0.131, shared envelope where required); API versions live in the path and published contracts are not silently broken.
- [ ] Exception handlers on the app own failure logging and safe HTTP mapping (no stack traces, internal paths, credentials, or raw upstream bodies); endpoints do not catch failures, inspect error results, select statuses, or translate errors to `HTTPException`.
- [ ] Route, dependency, and validation failures have centralized handlers, including `HTTPException` and `RequestValidationError`.
- [ ] Fast critical DB phases complete before streaming or cancellable external I/O, no DB session stays open across streams, and pre-stream `AppError` setup happens before returning `EventSourceResponse`.
- [ ] Only one consumer reads the request channel. Disconnect tests cover cancellation after body consumption and normal completion.
- [ ] Streaming tests cover early closure. Cleanup runs on every exit, preserves cancellation and distinguishes completion from disconnect.
- [ ] Streaming uploads and manifests enforce configured byte, item-count, and digest limits while reading chunks rather than trusting `Content-Length` alone.
- [ ] Local staging/artifact file access validates relative paths lexically (no `..` or absolute paths), opens first with `os.O_NOFOLLOW` via `dir_fd` (or safe segment traversal), and then checks `stat.S_ISREG(os.fstat(fd).st_mode)` on the open descriptor.
- [ ] Idempotency checks `(idempotency_key, request_hash)` (returning `409` on mismatch) and reserves quotas or slots atomically in the database before starting expensive external I/O.
- [ ] Best-effort background work has a retained task reference, observed failures, and shutdown handling; required side effects finish or enter a durable queue before success is acknowledged.
- [ ] Prometheus integration uses the selected monitoring helpers when installed, and metric resource labels use route templates.
