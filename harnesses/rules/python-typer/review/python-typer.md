---
description: MUST USE for reviewing Typer command interfaces, output, error behavior, and tests.
id: python-typer
reviewer: code
---

# CLI adapter review — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-typer/python-typer.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Commands use Typer and remain synchronous; async collaborators run through the shared run_async() helper.
- [ ] Command modules handle CLI I/O and use cases through the Container; they do not import SQLAlchemy, AsyncSession, or Redis.
- [ ] Component apps are registered by the root app, and command groups avoid duplicate top-level names.
- [ ] Parameters use Annotated metadata, commands and root callbacks have help docstrings, and prompts have non-interactive flag equivalents.
- [ ] Settings remain the environment contract; CLI parameters do not declare their own envvar.
- [ ] stdout contains result data and stderr contains progress, warnings, logs, and errors.
- [ ] Commands do not catch failures; cli_errors maps AppError to exit 1, while Click usage errors retain exit 2.
- [ ] CliRunner tests assert exit code and output and stub collaborators through Container.local(...).
