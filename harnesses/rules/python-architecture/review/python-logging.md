---
description: MUST USE for reviewing process logging configuration, handler filtering, and named logger levels.
id: python-logging
reviewer: code
---

# Logging setup — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-architecture/python-logging.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Verify `setup_logging()` is called once at process startup and `disable_existing_loggers` is false.
- [ ] Trace the root level to `Settings().LOG_LEVEL`, confirm the console handler uses `NOTSET`, and verify the formatter uses the configured shared format or documented fallback.
- [ ] Check the console handler writes to stdout and the base configuration does not name integrations owned by other rules.
- [ ] For a custom named logger level, verify its Settings field and confirm the handler does not filter out that level.
- [ ] Confirm logging setup and log calls do not emit credentials, auth headers, secret URL parameters, raw payloads, or sensitive user data.
