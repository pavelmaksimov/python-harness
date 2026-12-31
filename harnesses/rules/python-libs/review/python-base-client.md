---
description: MUST USE for reviewing outbound HTTP client selection, error mapping, retries, and test seams.
id: python-base-client
reviewer: code
---

# Outbound HTTP adapters — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-libs/python-base-client.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] The service uses only the developer-selected sync or async client implementation.
- [ ] External APIs live in infrastructure adapters and the shared client belongs to the adapters layer.
- [ ] Monitoring names and dynamic resource templates avoid embedding IDs; status and transport failures map to application errors.
- [ ] Borrowed sessions are reused and closed only by their owner; JSON uses orjson and status mapping does not use `raise_for_status`.
- [ ] Retries wrap adapter methods and include only retryable failures; callbacks are not duplicated by another monitored client.
- [ ] Credentials stay wrapped (`SecretStr` or `repr`-redacted) until the request, sensitive headers are redacted before callbacks/logs and rebound in `finally:`, and raw payloads are not logged.
- [ ] Adapters with path/query tokens pass template URLs to callbacks/telemetry/exceptions and suppress transport chains with `from None`.
- [ ] Response bodies are read only through `response_to_native`, scrubbed of echoed secrets in credential-bearing adapters, and byte-capped for untrusted/large streams.
- [ ] Outbound calls use `zapros_mocks`; use cases substitute adapters through the container.
