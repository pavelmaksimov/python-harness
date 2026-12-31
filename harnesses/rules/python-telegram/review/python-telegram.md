---
description: MUST USE for reviewing Telegram bot handlers, startup, error boundaries, and decorators.
id: python-telegram
reviewer: code
---

# Telegram bot adapter review — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-telegram/python-telegram.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] The application uses python-telegram-bot and handlers live at the stated component or shared locations.
- [ ] Handlers resolve collaborators through the Container and call use cases; they do not import SQLAlchemy, AsyncSession, or Redis.
- [ ] Bot tokens come from Settings as SecretStr and are unwrapped only when passed to the builder.
- [ ] The bot process uses uvloop, the builder configures request/rate limiting/concurrent updates, and polling starts through the updater.
- [ ] processing_errors is the only user-facing failure boundary; handlers do not swallow exceptions.
- [ ] Decorator order follows Python's bottom-to-top application: timeout outermost, error boundary around the handler, tracking inside that boundary, and auth innermost only when an auth collaborator already exists.
- [ ] Monitoring transport and action tracking are added only when the monitoring harness is installed.
- [ ] Missing shared helper or app modules use the supplied companion references.
