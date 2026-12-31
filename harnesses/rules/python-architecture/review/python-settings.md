---
description: MUST USE for reviewing Settings declarations, secret handling, environment examples, and test overrides.
id: python-settings
reviewer: code
---

# Settings — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-architecture/python-settings.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Verify every environment-backed value has a declared `SettingsValidator` field and uses the documented uppercase field name.
- [ ] Check secret fields use `SecretStr`, call sites unwrap only when needed, and `env.example` contains names without secret values.
- [ ] Confirm application code reads fields through `Settings()` rather than `os.getenv` or `os.environ`, and does not bind or store the proxy in defaults or constructors.
- [ ] Do not inspect process environment or `.env`; verify test overrides use the intended context-local or serialized process-wide mechanism.
