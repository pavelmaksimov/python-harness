---
description: MUST USE for reviewing FastAPI rate-limit integration, lifecycle, layering, and e2e coverage.
id: python-fastapi-limiter
reviewer: code
---

# Rate limiting — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-libs/python-fastapi-limiter.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] The lockfile and installed package support the selected `fastapi-limiter` API.
- [ ] One Redis client is supplied by the adapter layer; limiter init and close are awaited through the app lifespan.
- [ ] Async lifecycle callables are resolved from the container without caching coroutine objects.
- [ ] Limits are declared as route dependencies, and identifiers/callbacks preserve the intended client identity and 429 response.
- [ ] `layers.toml` keeps Redis in adapters/repositories and permits the limiter in its intended layers.
- [ ] E2E tests prove allowed calls, 429 plus `Retry-After`, and counter reset between tests without disabling or patching the limiter.
