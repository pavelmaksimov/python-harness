# SOURCES.md — materials the harness is built from

Single index of every external material used to author or refresh this catalog:
official docs, repos, PyPI pages, articles, blog posts, and examples.
Per-ID refresh maps (`harnesses/<type>/<id>/UPSTREAM.md`) are detail;
this file is the obligatory entry point and must link them when they exist.

Rules for working with this file live in `AGENTS.md` → section **Sources log**.

Format per row: `ID | What was taken | Links`. Keep links bare URLs, one per
line inside the cell or comma-separated. No secrets, tokens, or private URLs.

## Core

| ID | What was taken | Links |
|---|---|---|
| `conventional-commits` | Spec 1.0.0, message format | https://www.conventionalcommits.org/en/v1.0.0/ |
| `keep-a-changelog` | Spec 1.1.0, release-section format | https://keepachangelog.com/en/1.1.0/ |
| `python-tooling` | uv, Ruff, Black, isort, pre-commit conventions | https://github.com/pavelmaksimov/python-harness |
| `python-workflow` | Navigation, isolated git worktree, contract discipline, and verification conventions (context-only rule, no review half) | https://github.com/pavelmaksimov/python-harness, https://git-scm.com/docs/git-worktree |
| `python-libs` | FSM / retry / HTTP / speech helper design; Zapros client API for the HTTP helper | https://github.com/pavelmaksimov/python-harness, https://github.com/kap-sh/zapros, https://zapros.dev |
| `python-architecture` | Module layout, composition and substitution contracts, layers, DI, settings, logging (with secret/PII redaction), exceptions (safe error boundaries), Entity domain model (identity, invariants, domain functions, ORM ↔ Entity mapping), thin readable use cases (delegating orchestration) | https://github.com/pavelmaksimov/python-harness, https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html, https://www.domainlanguage.com/wp-content/uploads/2016/05/DDD_Reference_2015-03.pdf, https://martinfowler.com/bliki/AnemicDomainModel.html, https://martinfowler.com/eaaCatalog/dataMapper.html, https://docs.python.org/3/library/dataclasses.html, https://docs.python.org/3/library/asyncio-task.html, https://docs.python.org/3/library/asyncio-sync.html, https://docs.pydantic.dev/latest/concepts/pydantic_settings/, https://docs.python.org/3/library/typing.html#typing.Protocol, https://github.com/microsoft/amplifier-bundle-systems-design/blob/main/skills/design-philosophy-object-oriented/SKILL.md |
| `python-fsm` | StateMachine design of this repo | https://github.com/pavelmaksimov/python-harness |
| `python-retry` | Retry-helper design of this repo | https://github.com/pavelmaksimov/python-harness |
| `python-stdlib-first-review` | Suggest-mode review: itertools / functools / cachetools / collections / heapq / bisect / operator replacement patterns | https://docs.python.org/3/library/itertools.html, https://docs.python.org/3/library/functools.html, https://docs.python.org/3/library/collections.html, https://docs.python.org/3/library/heapq.html, https://docs.python.org/3/library/bisect.html, https://docs.python.org/3/library/operator.html, https://docs.python.org/3/library/keyword.html, https://pypi.org/project/cachetools/ · Detail map: `harnesses/skills/python-stdlib-first-review/UPSTREAM.md` |
| `python-tests` | Selective fixtures, owned literals, per-call single-use headers, failure-path secret-redaction checks (`capture_locals`), TestClient lifecycle, idempotent companions; Zapros built-in HTTP mocking (`MockMiddleware` / `mock_http`) | https://github.com/pavelmaksimov/python-harness, https://mtlynch.io/good-developers-bad-tests/, https://habr.com/ru/companies/otus/articles/768494/, https://www.starlette.io/testclient/, https://zapros.dev/mocking, https://docs.python.org/3/library/traceback.html#traceback.TracebackException.from_exception |
| `python-freezegun` | Stopped clock examples and async clock isolation | https://github.com/spulec/freezegun |
| `python-polyfactory` | Factory declaration, SQLAlchemyFactory, fields, custom types, model coverage; complex typed data with outcome-relevant overrides kept in tests | https://polyfactory.litestar.dev/latest/usage/index.html, https://polyfactory.litestar.dev/latest/usage/declaring_factories.html, https://polyfactory.litestar.dev/latest/usage/library_factories/sqlalchemy_factory.html, https://polyfactory.litestar.dev/latest/usage/configuration.html, https://polyfactory.litestar.dev/latest/usage/handling_custom_types.html, https://polyfactory.litestar.dev/latest/usage/model_coverage.html, https://polyfactory.litestar.dev/latest/usage/fields.html, https://polyfactory.litestar.dev/latest/usage/decorators.html, https://github.com/litestar-org/polyfactory, https://habr.com/ru/companies/otus/articles/768494/ · Detail map: `harnesses/rules/python-polyfactory/UPSTREAM.md` |
| `python-semver` | SemVer 2.0.0 spec; PEP 440 note | https://semver.org/spec/v2.0.0.html, https://packaging.python.org/en/latest/specifications/version-specifiers/ · Detail map: `harnesses/skills/python-semver/UPSTREAM.md` |

## Adapters

| ID | What was taken | Links |
|---|---|---|
| `python-fastapi` | FastAPI exception handlers, Pydantic JSON serialization (>=0.131), Starlette error boundary, Cancellable work, SSE disconnect / two-phase DB separation, upload/file boundaries (`O_NOFOLLOW`), and idempotency/quota boundaries | https://fastapi.tiangolo.com/tutorial/handling-errors/, https://fastapi.tiangolo.com/advanced/custom-response/, https://www.starlette.io/exceptions/, https://github.com/pavelmaksimov/python-harness, https://docs.python.org/3/library/asyncio-task.html, https://docs.python.org/3/library/os.html#os.O_NOFOLLOW, https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html, https://medium.com/@shimovolos.stas/your-llm-is-streaming-to-nobody-how-to-handle-client-disconnects-in-fastapi-8cdf8c5d519e, https://asgi.readthedocs.io/en/stable/specs/www.html#disconnect-receive-event |
| `python-jwt` | Layered auth flow, required JWT claims, Argon2/bcrypt extras | https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/, https://pyjwt.readthedocs.io/en/stable/usage.html, https://frankie567.github.io/pwdlib/guide/ |
| `python-base-client` | Outbound HTTP adapter design, header/body/path credential redaction, and Zapros client error model | https://github.com/pavelmaksimov/python-harness, https://github.com/kap-sh/zapros, https://zapros.dev |
| `zapros` | Reference row only: upstream agent skill for the zapros client (sending requests, extending handlers, testing and mocking); skill and package stay upstream | https://github.com/kap-sh/zapros, https://github.com/kap-sh/zapros/blob/main/skills/zapros/SKILL.md, https://zapros.dev |
| `python-sqlalchemy` | ORM structure of this repo | https://github.com/pavelmaksimov/python-harness, https://docs.sqlalchemy.org/en/20/orm/basic_relationships.html |
| `sqlalchemy` | SQLAlchemy 2.x docs (models, queries, sessions, dialects); PostgreSQL atomic counter updates/upserts, row-lock contention, HOT, sequences, and runtime statistics | https://docs.sqlalchemy.org/, https://docs.sqlalchemy.org/en/20/orm/queryguide/dml.html, https://docs.sqlalchemy.org/en/20/dialects/postgresql.html, https://www.postgresql.org/docs/current/sql-update.html, https://www.postgresql.org/docs/current/sql-insert.html#SQL-ON-CONFLICT, https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS, https://www.postgresql.org/docs/current/storage-hot.html, https://www.postgresql.org/docs/current/functions-sequence.html, https://www.postgresql.org/docs/current/monitoring-stats.html |
| `python-db-sessions` | Container-managed Database adapter, task-local session/transaction lifecycle, two-phase streaming separation, and atomic DB reservation/locking | https://github.com/pavelmaksimov/python-harness, https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html, https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-ROWS |
| `python-alembic` | Alembic env / autogenerate conventions | https://alembic.sqlalchemy.org/ |
| `python-fastcrud` | Upstream FastCRUD method, filter, pagination and commit semantics, bundled library skill; local repository and transaction integration | https://github.com/benavlabs/fastcrud, https://benavlabs.github.io/fastcrud/api/fastcrud/, https://benavlabs.github.io/fastcrud/usage/crud/, https://benavlabs.github.io/fastcrud/advanced/crud/, https://benavlabs.github.io/fastcrud/advanced/filters/ |
| `python-sqladmin` | ModelView registration, session middleware ownership, explicit credential boundaries | https://github.com/smithyhq/sqladmin, https://raw.githubusercontent.com/aminalaee/sqladmin/main/sqladmin/authentication.py, https://raw.githubusercontent.com/aminalaee/sqladmin/main/docs/configurations.md |
| `python-redis` | Redis / Valkey cache adapter design, per-entity Cluster hash tags, mandatory TTL, and fail-open / fail-closed boundaries | https://github.com/pavelmaksimov/python-harness, https://valkey.io/topics/cluster-spec/, https://github.com/valkey-io/valkey-py |
| `python-fastapi-limiter` | fastapi-limiter `RateLimiter` usage | https://github.com/long2ice/fastapi-limiter |
| `python-telegram` | python-telegram-bot polling / handlers | https://docs.python-telegram-bot.org/ |
| `python-typer` | Typer explicit app, commands, options/arguments, callbacks, parameter types, testing (`CliRunner`), package scripts; sync commands only — async bridge via `asyncio.Runner`; usage exit code 2 | https://typer.tiangolo.com/, https://github.com/fastapi/typer, https://click.palletsprojects.com/ |
| `cli-design` | CLI system-type patterns adapted (not vendored): command trees, flag discipline, stdout/stderr contract, exit codes, config layering, output-as-API semver, anti-patterns | https://github.com/microsoft/amplifier-bundle-systems-design, https://github.com/microsoft/amplifier-bundle-systems-design/blob/main/skills/system-type-cli-tool/SKILL.md |
| `python-monitoring` | `llm_common` Prometheus helpers (not PyPI `pycommons`) | https://pypi.org/project/llm_common/ |

## Enforcement

| ID | What was taken | Links |
|---|---|---|
| `layers-linter` | Import boundaries and unambiguous template layer ownership | https://github.com/pavelmaksimov/layers-linter |
| `domain-types-linter` | Domain-type annotation rules | https://github.com/pavelmaksimov/domain-types-linter |
| `nocomment-linter` | Safe removal of ordinary comments and AST docstrings; tooling-comment preservation and configuration contract | https://github.com/pavelmaksimov/nocomment-linter |
| `patch-linter` | No-patch / no-monkeypatch rule | https://github.com/pavelmaksimov/patch-linter |
| `di-linter` | DI construction rules | https://github.com/pavelmaksimov/di-linter |
| `dddlint` | Unique-name (`duplicate`) rule | https://github.com/benomahony/dddlint |
| `python-coverage` | Coverage-gate design of this repo | https://github.com/pavelmaksimov/python-harness, https://pytest-cov.readthedocs.io/en/latest/config.html |

## Review

Generated from the `review/` half of the rule pairs; `tools/build_review_skills.py` is the assembler.

| ID | What was taken | Links |
|---|---|---|
| `python-review-code` | Architecture, adapter, and convention criteria from every rule whose `reviewer` is `code` | https://github.com/pavelmaksimov/python-harness, https://cursor.com/docs/agent/skills |
| `python-review-tests` | Scenario, fixture, factory, and frozen-clock criteria from the rules whose `reviewer` is `tests` | https://github.com/pavelmaksimov/python-harness, https://cursor.com/docs/agent/skills |
| `python-review` | Single review sub-agent that picks the review skill a change needs (code, tests, or both) | https://github.com/pavelmaksimov/python-harness, https://cursor.com/docs/agent/agents |

## Setup skill

| ID | What was taken | Links |
|---|---|---|
| `setup-python-harness` | Release selection, legacy rule migration, optional disconnect helper, authorization reuse, partial-version stamp semantics | https://github.com/pavelmaksimov/python-harness |

## General / cross-cutting

_Articles, posts, and examples that influenced several IDs at once. Add rows here instead of duplicating links across tables._

| Topic | Links |
|---|---|
| amplifier systems-design bundle — sections in `python-retry` / `python-fsm` / `python-redis` (never vendored) | https://github.com/microsoft/amplifier-bundle-systems-design |
| context/review rule split, generated review skills, reviewer sub-agents, concise rule hygiene | https://cursor.com/docs/rules, https://cursor.com/docs/agent/skills, https://cursor.com/docs/agent/subagents, https://agent-plugins.org/, https://claude.dev/blog/rethinking-claude-code-best-practices/ |
| logging, exception, and outbound HTTP secret redaction (`python-logging`, `python-exceptions`, `python-base-client`, `python-tooling`) | https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html |
