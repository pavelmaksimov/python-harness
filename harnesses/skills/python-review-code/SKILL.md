---
name: python-review-code
description: MUST USE for reviewing a change against the code rules — architecture and layer boundaries, external-system adapters, and the general Python conventions.
---

# Code review

Load this skill when the change touches production code: modules or layers, entities, use cases, the container, adapters, ORM models, migrations, HTTP clients, cache, bots, CLI, metrics, errors, settings, logging, or tooling.

Paths below are relative to the target repository root.

## How to review

1. Read the change, then match it against the **Applies to** column. The
   trigger paths in a rule's context file hint, they do not decide, so judge
   by the subject and prefer reading a rule you are unsure about.
2. For every matching rule, read the review text at the **Review text** path —
   the `## Review criteria` checklist — and the paired **Context rule** path,
   which owns the design the criteria check. Verify every item against the
   change. Read only the rules you need.
3. Review only rules installed in this project: the **Context rule** path must
   exist under `.cursor/rules/`. Skip the rest.
4. Every rule has exactly one reviewer, and the rules below are yours. A rule
   that is not in this table belongs to the other review skill, so running
   both reviewers never checks one rule twice.
5. Report every violation as `path:line — rule ID — what to change`, then list
   the rules you checked and the reason for each skip.

| Rule ID | Applies to | Review text | Context rule |
|---|---|---|---|
| `python-alembic` | Alembic configuration, migration revisions, and safe execution plans | `.cursor/harness-rules/python-alembic/review/python-alembic.md` | `.cursor/rules/python-alembic/python-alembic.mdc` |
| `python-architecture` | Python module placement, layer boundaries, and architecture checks | `.cursor/harness-rules/python-architecture/review/python-architecture.md` | `.cursor/rules/python-architecture/python-architecture.mdc` |
| `python-development-rules` | Resource lifecycles, concurrency bounds, and configurable Python logging | `.cursor/harness-rules/python-architecture/review/python-development-rules.md` | `.cursor/rules/python-architecture/python-development-rules.mdc` |
| `python-di` | Lazy dependency construction, proxy use, and override isolation | `.cursor/harness-rules/python-architecture/review/python-di.md` | `.cursor/rules/python-architecture/python-di.mdc` |
| `python-entity` | Entity identity, invariant ownership, and domain-layer purity | `.cursor/harness-rules/python-architecture/review/python-entity.md` | `.cursor/rules/python-architecture/python-entity.mdc` |
| `python-exceptions` | Application error ownership, adapter translation, and endpoint propagation | `.cursor/harness-rules/python-architecture/review/python-exceptions.md` | `.cursor/rules/python-architecture/python-exceptions.mdc` |
| `python-logging` | Process logging configuration, handler filtering, and named logger levels | `.cursor/harness-rules/python-architecture/review/python-logging.md` | `.cursor/rules/python-architecture/python-logging.mdc` |
| `python-settings` | Settings declarations, secret handling, environment examples, and test overrides | `.cursor/harness-rules/python-architecture/review/python-settings.md` | `.cursor/rules/python-architecture/python-settings.mdc` |
| `python-usecase` | Use Case ownership, scenario flow, and delegation to collaborators | `.cursor/harness-rules/python-architecture/review/python-usecase.md` | `.cursor/rules/python-architecture/python-usecase.mdc` |
| `python-db-sessions` | Database session ownership, transaction scope, and shutdown | `.cursor/harness-rules/python-db-sessions/review/python-db-sessions.md` | `.cursor/rules/python-db-sessions/python-db-sessions.mdc` |
| `python-fastapi` | FastAPI endpoints, HTTP boundaries, error mapping, responses, and disconnect handling | `.cursor/harness-rules/python-fastapi/review/python-fastapi.md` | `.cursor/rules/python-fastapi/python-fastapi.mdc` |
| `python-fastcrud` | FastCRUD filters, bounded reads, transaction ownership, and entity mapping | `.cursor/harness-rules/python-fastcrud/review/python-fastcrud.md` | `.cursor/rules/python-fastcrud/python-fastcrud.mdc` |
| `python-base-client` | Outbound HTTP client selection, error mapping, retries, and test seams | `.cursor/harness-rules/python-libs/review/python-base-client.md` | `.cursor/rules/python-libs/python-base-client.mdc` |
| `python-fastapi-limiter` | FastAPI rate-limit integration, lifecycle, layering, and e2e coverage | `.cursor/harness-rules/python-libs/review/python-fastapi-limiter.md` | `.cursor/rules/python-libs/python-fastapi-limiter.mdc` |
| `python-fsm` | State-machine use, transitions, and persistence boundaries | `.cursor/harness-rules/python-libs/review/python-fsm.md` | `.cursor/rules/python-libs/python-fsm.mdc` |
| `python-jwt` | JWT authentication boundaries, claim validation, password safety, and tests | `.cursor/harness-rules/python-libs/review/python-jwt.md` | `.cursor/rules/python-libs/python-jwt.mdc` |
| `python-libs` | Selection of reusable infrastructure helpers and their companion guidance | `.cursor/harness-rules/python-libs/review/python-libs.md` | `.cursor/rules/python-libs/python-libs.mdc` |
| `python-retry` | Retry safety, exception selection, bounds, and logging | `.cursor/harness-rules/python-libs/review/python-retry.md` | `.cursor/rules/python-libs/python-retry.mdc` |
| `python-sqladmin` | SQLAdmin authentication, exposed operations, and layer boundaries | `.cursor/harness-rules/python-libs/review/python-sqladmin.md` | `.cursor/rules/python-libs/python-sqladmin.mdc` |
| `python-monitoring` | Prometheus initialization, labels, and integration ownership | `.cursor/harness-rules/python-monitoring/review/python-monitoring.md` | `.cursor/rules/python-monitoring/python-monitoring.mdc` |
| `python-redis` | Redis or Valkey cache adapters, key construction, TTLs, failure modes, transactions, and serialization | `.cursor/harness-rules/python-redis/review/python-redis.md` | `.cursor/rules/python-redis/python-redis.mdc` |
| `python-sqlalchemy` | SQLAlchemy models, repositories, schema integrity, and query behavior | `.cursor/harness-rules/python-sqlalchemy/review/python-sqlalchemy.md` | `.cursor/rules/python-sqlalchemy/python-sqlalchemy.mdc` |
| `python-telegram` | Telegram bot handlers, startup, error boundaries, and decorators | `.cursor/harness-rules/python-telegram/review/python-telegram.md` | `.cursor/rules/python-telegram/python-telegram.mdc` |
| `python-tooling` | Python tooling choices against project configuration and code hygiene rules | `.cursor/harness-rules/python-tooling/review/python-tooling.md` | `.cursor/rules/python-tooling/python-tooling.mdc` |
| `python-typer` | Typer command interfaces, output, error behavior, and tests | `.cursor/harness-rules/python-typer/review/python-typer.md` | `.cursor/rules/python-typer/python-typer.mdc` |

## Companion skills

These are catalog skills, not rules in this skill's table. Load the
skill when its description matches the change.

| Skill | Use when | Skill file |
|---|---|---|
| `python-stdlib-first-review` | Reviewing Python code for stdlib and batteries-included replacement opportunities — before hand-rolling iteration, caching, or data-structure helpers | `.cursor/skills/python-stdlib-first-review/SKILL.md` |
| `sqlalchemy` | Writing or reviewing SQLAlchemy models, relationships, queries, sessions, transactions, or database-specific SQL. Applies SQLAlchemy 2.x best practices for Declarative ORM, the statement query API, loader strategies, and supported dialects | `.cursor/skills/sqlalchemy/SKILL.md` |
