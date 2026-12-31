# python-harness

Opinionated agent harness catalog for Python backend services.

**Catalog version:** `1.4.0` (see root `VERSION`).

It is both:

- a showcase of practical Python agent rules and enforcement skills;
- a bootstrap source for new Python repositories.

Default package root is `project/` (substitute globs if the repo differs).
Async entrypoints use uvloop: FastAPI via uvicorn `--loop uvloop`; other
processes via `asyncio.Runner(loop_factory=uvloop.new_event_loop)`
(`python-telegram` for the bot, `python-typer` for the CLI).

For non-Python agent harnesses, standards, and reference tooling, see
[agent-setup](https://github.com/pavelmaksimov/agent-setup).

## Bootstrap a new repository

Open a clean repository in your coding agent and send:

```text
Read and follow:
https://raw.githubusercontent.com/pavelmaksimov/python-harness/master/skills/setup-python-harness/SKILL.md

Inspect this repository, ask which Python harness bands I want
(core / adapters / enforcement / review), recommend a compatible set, and install
only the set I approve.
```

The setup skill reads this README catalog, presents the four bands, asks only
what it cannot infer, and installs **installable** entries after approval.
**Reference** / hybrid notes (upstream tools) are printed from the Notes column.

Installed copies are snapshots stamped with the catalog `VERSION`. Periodically
update them from this repository (re-run the bootstrap skill or re-copy the
approved installable paths) when the local `.cursor/python-harness-version`
differs from the source `VERSION`.

## Upgrade from 1.3

Ask the setup agent to compare installed rules with the new catalog.
The architecture bundle now owns structure, development, exceptions, settings, logging and dependency injection.
The HTTP client, retry and state machine rules moved to `python-libs`.
For speech integrations, compare the old `python-speech` skill with the selected `python-libs/SPEECH.md` template.
For libraries, replace the old versioning rule with the `python-semver` skill.
Keep local changes when you move these rules.
Remove obsolete copies only after you check their replacements.
The review checklists belong in `.cursor/harness-rules/`. Keep only coding rules in `.cursor/rules/`.

## Version

The catalog has one shared version for the whole installable set (semver in
root `VERSION`, mirrored here). It is not a per-ID version.

On install, the setup skill writes that string to
`.cursor/python-harness-version` in the target (or `~/.cursor/python-harness-version`
for a personal install). Compare that file to this repo's `VERSION` (or to the
line above) to see whether the local snapshot is current.

| Where | What it means |
|---|---|
| This repo `VERSION` / README line | Latest catalog release in the source |
| Target `.cursor/python-harness-version` | Catalog version that was last installed there |

Bump `VERSION` (and the README line) when installable harnesses, the setup
skill, or catalog install semantics change. Docs-only README edits that do not
change what gets copied may leave the version unchanged.

## What Kind means

Kind answers: **where is the real product installed from?**

| Kind | Meaning |
|---|---|
| **installable** | This repo is the source of truth for the artifact. Copy from `harnesses/<type>/<id>/`. The underlying CLI/package may still need a separate upstream install (see Notes). |
| **reference** | Upstream is the source of truth for the whole product. Do not treat a local mirror as the product. |

Installable artifacts live only under typed dirs in `harnesses/` (`skills/`,
`rules/`, `hooks/`, `agents/`). Never vendor upstream/reference packs here.

## Rules: context and review

Rules with review criteria ship as pairs.

| File | What it is | Where it goes |
|---|---|---|
| `harnesses/rules/<owner>/context/<id>.mdc` | The rule itself: full authoring guidance — responsibilities, boundaries, canonical code shapes, do/don'ts | `.cursor/rules/<owner>/<id>.mdc` — the coding agent reads this |
| `harnesses/rules/<owner>/review/<id>.md` | The reviewer's half: a `## Review criteria` checklist plus the pointer to the context rule that owns the design | `.cursor/harness-rules/<owner>/review/<id>.md` — never a Cursor rule; the reviewer reads it from the review skill |

The context file is the single home of the rule's prose, detailed enough for the
coding agent to act from it alone; it keeps the Cursor trigger (`globs` or
`alwaysApply`). The review file keeps only its checklist and its single
`reviewer` — `code` or `tests` — the one review skill that checks that rule, and
names the context rule as the design contract its criteria check. The two review
skills partition the paired rules, so a rule never lives in two reviews and its
prose is stored once. A rule may also ship **context-only** — no review half, no
`reviewer` (workflow and navigation rules such as `python-workflow`): it installs
like any context rule and is listed in no review skill, so its post-task guidance
must be self-contained.

The review half installs under another root but keeps its catalog shape, so a
relative link inside it resolves in both places and nothing has to be copied:
`harnesses/rules` becomes `.cursor/harness-rules` and `harnesses/skills` becomes
`.cursor/skills` (the `context/` level flattens: `harnesses/rules/<owner>/context/`
becomes `.cursor/rules/<owner>/`). Review texts deliberately stay out of
`.cursor/rules/`, where rules loaders attach `.md` as well as `.mdc` — that would
put the criteria checklist into every session's context.

`tools/build_review_skills.py` generates one index file per review skill from the
review files. Never edit `harnesses/skills/python-review-*/SKILL.md` by hand:
change the rule and re-run

```bash
uv run --no-project python tools/build_review_skills.py
uv run --no-project python tools/build_review_skills.py --check
```

Every paired rule belongs to exactly one reviewer, so running several reviewers
never checks one rule twice. A skill can also declare `reviewer: <profile>` in its own
frontmatter to be listed as a companion skill of that review:
`python-stdlib-first-review` and `sqlalchemy` join the code review that way.

## Catalog

Four bands: install **core** for any Python service, add **adapters** the repo
actually uses, take `layers-linter`, `domain-types-linter`, and
`nocomment-linter` with the stack so the same boundaries and source-text
policy are enforced, and add the **review** skills so a reviewer checks the same
rules that the coding agent reads. Add `patch-linter` when automated tests are
selected. Install `conventional-commits` with every core bundle; when a
task changes tracked files without creating a commit, `python-workflow` ends
the response with a proposed Conventional Commit message. `keep-a-changelog`
is optional; when selected, the workflow records notable completed changes and
updates the current entry when a task is refined. `python-coverage` is optional —
offer it when automated tests
are selected; on approval it also appends the post-task coverage-gate step to
the installed `python-workflow` rule (catalog `COMPANION.md`). Without it, the
`python-workflow` coverage check stays skipped and no gate is configured.
`di-linter` is optional — add it when the repo uses Container/LazyInit and you
want DI001/DI002 enforced. If it is added, patch companion rules that already
pair the other linters so they mention it too.
`dddlint` is optional — add it to keep symbol names unique: one name, one
definition in the codebase (`duplicate` rule only; vocabulary features stay
off). If it is added, copy the sibling `dddlint.yaml` to the repository root.

```text
Core          conventional-commits · keep-a-changelog (optional) · python-tooling · python-workflow · python-libs · python-architecture · python-fsm · python-retry · python-stdlib-first-review · python-tests · python-freezegun · python-polyfactory · python-semver (libraries)
Adapters      python-fastapi · python-jwt · python-base-client · python-sqlalchemy · sqlalchemy · python-db-sessions · python-alembic · python-fastcrud · python-sqladmin · python-redis · python-fastapi-limiter · python-telegram · python-typer · python-monitoring
Enforcement   layers-linter · domain-types-linter · nocomment-linter · patch-linter · di-linter (optional) · dddlint (optional) · python-coverage (optional)
Review        python-review-code · python-review-tests · python-review (agent)
```

Recommended set for a FastAPI + Postgres service: every core and adapter row
that the repo uses, plus `layers-linter`, `domain-types-linter`, and
`nocomment-linter`; add `patch-linter` when automated tests are selected. Add
both `python-review-*` skills and the `python-review` agent whenever rules are
installed: they turn the same rules into a checkable review and tell a reviewer
which skill a change needs.
Add `python-freezegun` and `python-polyfactory` with every automated-test
bundle. Offer `keep-a-changelog` for post-task release notes, `di-linter`
as strict enforcement, and `dddlint` as optional unique-name enforcement. Add `python-semver` when
the repo is (or will be) a publishable Python library with a public API; skip
it for internal apps/services.
For a FastAPI API, add `python-fastapi`; ask separately whether Prometheus
monitoring is needed and add `python-monitoring` only when selected. Ask whether
users authenticate with JWT access tokens; a yes selects `python-jwt` (PyJWT +
pwdlib Argon2; token endpoint and `get_current_user` dependency; render
`SECURITY.md` into `project/libs/security.py`) — only with the database
bundle, whose `User` model fields the rule designs. Static operator token gates
stay in `python-fastapi`.
Skip `python-fastapi` when the repo has no inbound HTTP API.
Skip `python-base-client` when the repo has no outbound HTTP adapters. The full zapros
client guide is a catalog **reference** (`zapros`): upstream owns that skill, take it
from `kap-sh/zapros`; this catalog never copies it. Skip an adapter
when the repo has no database or no Redis cache. A selected database installs
`python-sqlalchemy`, the `sqlalchemy` skill, `python-db-sessions`, and
`python-alembic` together. Ask whether the project will use FastCRUD;
any project with that database bundle may additionally select
`python-fastcrud` for routine CRUD inside repositories. The FastCRUD package
and its bundled library skill come from upstream; this catalog supplies common
API usage plus transaction and Entity-boundary guidance. Ask whether the service needs an operator admin panel;
a yes selects `python-sqladmin` (SQLAlchemy models only), only with the database
bundle. Ask whether inbound FastAPI
routes need rate limiting; a yes selects `python-fastapi-limiter` together with
`python-redis` (shared Redis client and Settings). Ask whether the project also ships a
command-line interface; a yes selects `python-typer` together with the `cli-design` skill
and renders `python-typer/CLI_HELPERS.md` into `project/infrastructure/base/cli.py` and
`python-typer/CLI_APP.md` into `project/infrastructure/apps/cli.py`. Skip `python-typer`
when the repo has no CLI. Skip
`python-telegram` when the repo has no Telegram bot. Skip `python-monitoring`
when Prometheus monitoring is not selected. Render the speech adapter from
`python-libs` (`SPEECH.md`) when the project uses speech-to-text,
text-to-speech, or both; skip it when there is no speech I/O.
For SQLAlchemy-backed persistence, install `python-sqlalchemy` (project
structure: `Base` / `TimeMixin`, generic repositories), `python-db-sessions`
(runtime session lifecycle), and the `sqlalchemy` skill (low-level 2.x
mechanics: models, queries, dialects). The skill is architecture-neutral and
pairs with any project layout.

### Core

| ID | Name | Kind | Summary | Upstream | Install from |
|---|---|---|---|---|---|
| `conventional-commits` | Conventional Commits | installable | Default commit-message drafting and validation; `python-workflow` proposes a message after changed tasks that did not create a commit | https://www.conventionalcommits.org/en/v1.0.0/ | `harnesses/skills/conventional-commits/` → `.cursor/skills/conventional-commits/`; install with every core bundle |
| `keep-a-changelog` | Keep a Changelog | installable | Optional post-task changelog: SemVer release sections for libraries, ISO-date sections for projects without library versions; refinements update the current entry | https://keepachangelog.com/en/1.1.0/ | `harnesses/skills/keep-a-changelog/` → `.cursor/skills/keep-a-changelog/`; offer during onboarding, never auto-install |
| `python-tooling` | Python tooling | installable | uv, Ruff, Black, isort, pre-commit, log call sites | https://github.com/pavelmaksimov/python-harness | Rule: `harnesses/rules/python-tooling/context/` → `.cursor/rules/python-tooling/`. Merge selected Ruff / Black / isort tables from sibling `PYPROJECT.toml` into repo-root `pyproject.toml`; render sibling `PRE_COMMIT.yaml` into repo-root `.pre-commit-config.yaml`. Adapt package/test paths and selected hooks; preserve existing files unless the user approves a merge or replacement |
| `python-workflow` | Python workflow | installable | Navigate from `project/container.py` and Python modules; verify relevant checks directly or through permitted subagents; preserve reusable research; recall past changes from commit subjects with `CHANGELOG.md` details; propose uncreated commits | https://github.com/pavelmaksimov/python-harness | `harnesses/rules/python-workflow/context/` → `.cursor/rules/python-workflow/` (context-only: no review half) |
| `python-libs` | Python helper libraries | installable | Always-on index and disclosed implementations; optional integrations are selected individually | https://github.com/pavelmaksimov/python-harness | `harnesses/rules/python-libs/context/python-libs.mdc` → `.cursor/rules/python-libs/python-libs.mdc`; copy the selected sibling context rules and referenced templates only, never the entire directory blindly |
| `python-architecture` | Python structure | installable | Module layout, replaceable collaborators, rich Entity domain model, thin use cases, layers, adapters, domain types, `layers.toml`; sibling context rules: `python-entity.mdc`, `python-usecase.mdc`, `python-exceptions.mdc`, `python-settings.mdc`, `python-logging.mdc`, `python-di.mdc`, `python-development-rules.mdc` | https://github.com/pavelmaksimov/python-harness | `harnesses/rules/python-architecture/context/` → `.cursor/rules/python-architecture/`. Catalog-only `MIGRATION.md` (Service → Entity) is never copied; read it from the catalog only on an explicit migration request |
| `python-fsm` | Python FSM | installable | StateMachine / AsyncStateMachine, validated transitions | https://github.com/pavelmaksimov/python-harness | `harnesses/rules/python-libs/context/python-fsm.mdc` → `.cursor/rules/python-libs/python-fsm.mdc`; render `python-libs/FSM.md` to `project/libs/fsm.py` if missing |
| `python-retry` | Python retry | installable | `retry_on_exception` / `retry_unless_exception` for transient I/O | https://github.com/pavelmaksimov/python-harness | `harnesses/rules/python-libs/context/python-retry.mdc` → `.cursor/rules/python-libs/python-retry.mdc`; render `python-libs/RETRY.md` to `project/libs/retry.py` if missing |
| `python-stdlib-first-review` | Stdlib-first review | installable | On-demand Suggest-mode review: replace hand-rolled loops and caches with itertools, functools, cachetools, collections, heapq, bisect, operator | https://docs.python.org/3/library/ | Skill: `harnesses/skills/python-stdlib-first-review/` → `.cursor/skills/python-stdlib-first-review/`; install with every core bundle. Tool from stdlib (no install); `cachetools` via `uv add cachetools` only when used |
| `python-tests` | Python tests | installable | functional tests first, modular vs e2e, stubs and mocks, HTTP mocks, no patch | https://github.com/pavelmaksimov/python-harness | `harnesses/rules/python-tests/context/` → `.cursor/rules/python-tests/` |
| `python-freezegun` | Frozen time | installable | freezegun `freeze_time` — stopped UTC clock in tests, not `patch(datetime)` | https://github.com/spulec/freezegun | `harnesses/rules/python-freezegun/context/` → `.cursor/rules/python-freezegun/`. Package: `uv add --dev freezegun` |
| `python-polyfactory` | Polyfactory | installable | Complex typed test data through Polyfactory; ORM guidance disclosed in `FACTORIES_ORM.md` | https://github.com/litestar-org/polyfactory | `harnesses/rules/python-polyfactory/context/` → `.cursor/rules/python-polyfactory/`. Package: `uv add --dev polyfactory`; install with every automated-test bundle. Add `FACTORIES_ORM.md` only with `python-sqlalchemy` + `python-db-sessions` |
| `python-semver` | SemVer 2.0 (libraries) | installable | Semantic Versioning 2.0 for publishable libraries — public API, X.Y.Z bumps, pyproject version | https://semver.org/spec/v2.0.0.html | Skill: `harnesses/skills/python-semver/` → `.cursor/skills/python-semver/`. Optional; install when the repo is a library |

Templates: `python-tooling` → merge selected Ruff / Black / isort tables from
`PYPROJECT.toml` into repo-root `pyproject.toml`, and render `PRE_COMMIT.yaml` into
repo-root `.pre-commit-config.yaml` with package/test paths and optional hooks adapted;
copy the remaining templates only if missing: `python-architecture` → `BASE_SCHEMAS.md` into
`project/base/schemas.py`, `SETTINGS.md` into `project/settings.py`, `LOGGER.md` into
`project/logger.py`, and `STRUCTURES.md` into `project/libs/structures.py`;
`python-fsm` → render `harnesses/rules/python-libs/FSM.md` into `project/libs/fsm.py`;
`python-retry` → render `harnesses/rules/python-libs/RETRY.md` into `project/libs/retry.py`;
`python-tests` → `CONFTEST.md` into `tests/conftest.py` (HTTP core only);
when `python-sqlalchemy` and `python-db-sessions` are also approved →
`CONFTEST_DATABASE.md` into `tests/conftest.py`;
when `python-polyfactory` is approved → `FACTORIES.md` into `tests/factories.py`;
with `python-sqlalchemy` + `python-db-sessions`, also add `FACTORIES_ORM.md` to the rule
and merge its template.
After install, patch the installed context rule
`.cursor/rules/python-tests/python-tests.mdc` per catalog `COMPANION.md` for each
approved optional harness (do not copy `COMPANION.md` to the target).

### Adapters

| ID | Name | Kind | Summary | Upstream | Install from |
|---|---|---|---|---|---|
| `python-fastapi` | FastAPI HTTP | installable | FastAPI, SSE, Pydantic JSON serialization, URL versioning, AppError handlers, input/file bounds, zapros, uvloop | https://github.com/pavelmaksimov/python-harness | `harnesses/rules/python-fastapi/context/` → `.cursor/rules/python-fastapi/`. For approved cancellable work before a non-streaming response, render `python-fastapi/DISCONNECT.md` as `project/infrastructure/utils/disconnect.py`. |
| `python-jwt` | JWT auth | installable | PyJWT HS256 access tokens (token endpoint, `get_current_user` dependency) + pwdlib Argon2 password hashing with bcrypt rehash on login; defines the user persistence fields | https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/ | `harnesses/rules/python-libs/context/python-jwt.mdc` → `.cursor/rules/python-libs/python-jwt.mdc`; render `python-libs/SECURITY.md` to `project/libs/security.py` if missing. Packages: `uv add pyjwt "pwdlib[argon2,bcrypt]"`. With the database bundle; FastAPI APIs only |
| `python-base-client` | HTTP adapter helper | installable | Choose zapros `AsyncApi` or `SyncApi`; AppError mapping, retries, per-call session | https://github.com/pavelmaksimov/python-harness | `harnesses/rules/python-libs/context/python-base-client.mdc` → `.cursor/rules/python-libs/python-base-client.mdc`; render only the selected `python-libs/ASYNC_CLIENT.md` or `SYNC_CLIENT.md` to `project/infrastructure/base/http_client.py` |
| `zapros` | zapros client skill | reference | Upstream agent skill for the zapros async/sync HTTP client: sending requests, extending handlers, testing and mocking | https://github.com/kap-sh/zapros | Notes: upstream owns the product — take `skills/zapros/` from `kap-sh/zapros` and `uv add zapros` for the package; no local copy in this catalog. Read next to `python-base-client` |
| `python-sqlalchemy` | SQLAlchemy ORM | installable | ORM models, `Base` / `TimeMixin`, generic `ORMRepository` | https://github.com/pavelmaksimov/python-harness | `harnesses/rules/python-sqlalchemy/context/` → `.cursor/rules/python-sqlalchemy/` |
| `sqlalchemy` | SQLAlchemy 2.x practices (skill) | installable | Low-level, architecture-neutral ORM models, 2.0 query API, loader strategies, session semantics, dialect rules (PostgreSQL, MySQL/MariaDB, SQLite, SQL Server, Oracle), and PostgreSQL hot-counter concurrency | https://docs.sqlalchemy.org/ | Skill: `harnesses/skills/sqlalchemy/` → `.cursor/skills/sqlalchemy/` (copy the whole dir: `SKILL.md` + `references/`). Content follows the official SQLAlchemy and PostgreSQL documentation; skill from this repo. Pairs with `python-sqlalchemy` (structure) and `python-db-sessions` (sessions) but forces no architecture |
| `python-db-sessions` | Database adapter | installable | Container-managed `Database`: async engine, task-local sessions, transactions, explicit savepoints and pool lifecycle | https://github.com/pavelmaksimov/python-harness | `harnesses/rules/python-db-sessions/context/` → `.cursor/rules/python-db-sessions/` |
| `python-alembic` | Alembic migrations | installable | Async Alembic env, autogenerate from ORM models, versions outside `project/` | https://alembic.sqlalchemy.org/ | `harnesses/rules/python-alembic/context/` → `.cursor/rules/python-alembic/` |
| `python-fastcrud` | FastCRUD repository adapter | installable | Common FastCRUD API calls, filters, and pagination inside Container-managed Entity repositories | https://github.com/benavlabs/fastcrud | Rule: `harnesses/rules/python-fastcrud/context/` → `.cursor/rules/python-fastcrud/`. Upstream package: `uv add fastcrud`; upstream bundled skill for advanced API: run `uvx library-skills` in the target repo after installing the package. Select for projects with the database bundle that use FastCRUD |
| `python-sqladmin` | sqladmin panel | installable | Admin UI over SQLAlchemy models mounted on the FastAPI app; authenticated operators, explicit column lists | https://github.com/smithyhq/sqladmin | `harnesses/rules/python-libs/context/python-sqladmin.mdc` → `.cursor/rules/python-libs/python-sqladmin.mdc`. Package: `uv add sqladmin[auth]`. Only with the database bundle |
| `python-redis` | Redis / Valkey cache | installable | Prefixed keys (per-entity Cluster hash tags in `key_template`), mandatory TTL, fail-open/fail-closed boundaries, `CacheRepository`, `redis_atransaction`, orjson | https://github.com/pavelmaksimov/python-harness | `harnesses/rules/python-redis/context/` → `.cursor/rules/python-redis/` |
| `python-fastapi-limiter` | Route rate limiting | installable | fastapi-limiter `RateLimiter` dependencies on routers/endpoints; Redis counters, 429 + `Retry-After` | https://github.com/long2ice/fastapi-limiter | `harnesses/rules/python-libs/context/python-fastapi-limiter.mdc` → `.cursor/rules/python-libs/python-fastapi-limiter.mdc`. Package: `uv add fastapi-limiter`. Install with `python-redis` (shared Redis client and Settings); FastAPI APIs only |
| `python-telegram` | Telegram bot | installable | python-telegram-bot polling, handlers, error decorators | https://docs.python-telegram-bot.org/ | `harnesses/rules/python-telegram/context/` → `.cursor/rules/python-telegram/` |
| `python-typer` | CLI (Typer) | installable | Typer command modules, root app assembly, `run_async` / `cli_errors`, exit codes 0/1/2, CliRunner tests | https://typer.tiangolo.com/ | Rule: `harnesses/rules/python-typer/context/` → `.cursor/rules/python-typer/`. Render sibling `CLI_HELPERS.md` into `project/infrastructure/base/cli.py` and `CLI_APP.md` into `project/infrastructure/apps/cli.py` (copy only if missing). Package: `uv add typer`. Install with the `cli-design` skill |
| `cli-design` | CLI design (skill) | installable | On-demand CLI interface design and review: command tree, flags vs prompts, stdout/stderr contract, exit codes, config layering, compatibility, distribution, anti-patterns | https://github.com/microsoft/amplifier-bundle-systems-design | Skill: `harnesses/skills/cli-design/` → `.cursor/skills/cli-design/`. Patterns adapted from amplifier `system-type-cli-tool`, not vendored. Install together with `python-typer` |
| `python-monitoring` | Prometheus metrics | installable | FastAPI `/prometheus`, action tracking, monitored httpx | https://pypi.org/project/llm_common/ | Rule: `harnesses/rules/python-monitoring/context/` → `.cursor/rules/python-monitoring/`. Tool from PyPI `llm_common` (`uv add llm_common prometheus_client`); skill/rule from this repo. Do not confuse with PyPI `pycommons`. |

Templates (copy only if missing): `python-base-client` → developer chooses
`harnesses/rules/python-libs/ASYNC_CLIENT.md` or `SYNC_CLIENT.md`; render only that
implementation into `project/infrastructure/base/http_client.py` (never combine them);
`python-jwt` → `SECURITY.md` into `project/libs/security.py`;
`python-sqlalchemy` → `BASE_MODELS.md` into `project/base/models.py` and, when multiple
repositories share the base, `BASE_REPOSITORIES.md` into `project/base/repositories.py`;
`python-db-sessions` → `DATABASE.md` into `project/infrastructure/adapters/database.py`,
register `Database` as the Container's `database` service, and close its pool during process shutdown;
`python-alembic` → `ENV.md` into
`alembic/env.py`; `python-redis` → adapter from `CACHE.md` into
`project/infrastructure/adapters/acache.py` and `CacheRepository` into
`project/base/repositories.py`; `python-typer` → `CLI_HELPERS.md` into
`project/infrastructure/base/cli.py` and `CLI_APP.md` into
`project/infrastructure/apps/cli.py`; `python-telegram` → `TELEGRAM.md`
into `project/infrastructure/base/telegram.py` and `BOT.md` into
`project/infrastructure/apps/bot.py`; speech (`python-libs`) → `SPEECH.md` into
`project/infrastructure/adapters/speech.py` (only when the repo uses speech I/O).

### Enforcement

Hybrid: tool from upstream, skill from this repo.

| ID | Name | Kind | Summary | Upstream | Notes |
|---|---|---|---|---|---|
| `layers-linter` | layers-linter | installable | Import boundaries between layers and libraries | https://github.com/pavelmaksimov/layers-linter | Tool: `uvx layers-linter`. Skill: `harnesses/skills/layers-linter/` → `.cursor/skills/layers-linter/`. Template: sibling `layers.toml` → repo-root `layers.toml` (copy only if missing; substitute package name if not `project/`) |
| `domain-types-linter` | domain-types-linter | installable | Domain types in business-logic annotations | https://github.com/pavelmaksimov/domain-types-linter | Tool: `uvx --from domain-types-linter dt-linter`. Skill: `harnesses/skills/domain-types-linter/SKILL.md` → `.cursor/skills/domain-types-linter/SKILL.md` |
| `nocomment-linter` | nocomment-linter | installable | Remove comments and docstrings from production Python code; keep tests excluded | https://github.com/pavelmaksimov/nocomment-linter | Tool: `uvx nocomment-linter --fix`. Skill: `harnesses/skills/nocomment-linter/` → `.cursor/skills/nocomment-linter/`. Merge sibling `PYPROJECT.toml` `[tool.nocomment-linter]` into repo-root `pyproject.toml`; adapt the test-root exclusion and preserve conflicting target values until approved |
| `patch-linter` | patch-linter | installable | Forbid `unittest.mock.patch` and pytest `monkeypatch` in tests | https://github.com/pavelmaksimov/patch-linter | Tool: `uvx patch-linter`. Skill: `harnesses/skills/patch-linter/SKILL.md` → `.cursor/skills/patch-linter/SKILL.md` |
| `di-linter` | di-linter | installable | Optional. In-process construction and test patches | https://github.com/pavelmaksimov/di-linter | Tool: `uvx di-linter`. Skill: `harnesses/skills/di-linter/` → `.cursor/skills/di-linter/`. Template: sibling `di.toml` → repo-root `di.toml` (copy only if missing; substitute package name if not `project/`). If added, patch companion rules so they pair it with the other linters |
| `dddlint` | dddlint | installable | Optional. Unique symbol names — one name, one definition in the codebase | https://github.com/benomahony/dddlint | Tool: `uvx dddlint lint` (`uv add --dev dddlint`). Skill: `harnesses/skills/dddlint/` → `.cursor/skills/dddlint/`. Template: sibling `dddlint.yaml` → repo-root `dddlint.yaml` (copy only if missing). Name-uniqueness (`duplicate`) only: keep `forbidden` / `synonyms` empty and `enforce_canonical: false`; do not configure vocabulary features |
| `python-coverage` | Coverage gate (pytest-cov) | installable | Optional. Enforce combined statement-and-branch coverage ≥ `fail_under` (default 95%), or diff mode: changed lines vs base branch at 100% (`diff-cover`) for legacy baselines; skill closes reported gaps with tests | https://github.com/pavelmaksimov/python-harness | Skill: `harnesses/skills/python-coverage/` → `.cursor/skills/python-coverage/`. Merge `[tool.coverage.*]` tables from sibling `PYPROJECT.md` into repo-root `pyproject.toml` (copy only missing tables/keys). Packages: `uv add --dev pytest-cov`; diff mode adds `uv add --dev diff-cover`. Offer when automated tests are selected; never auto-install |

Templates (copy only if missing): `layers-linter` → `layers.toml` into repo-root
`layers.toml`; `di-linter` → `di.toml` into repo-root `di.toml`; `dddlint` →
`dddlint.yaml` into repo-root `dddlint.yaml`. Substitute
`project` if the package name differs. `python-coverage` merges sibling
`PYPROJECT.md` `[tool.coverage.*]` into repo-root `pyproject.toml` (no
standalone file; substitute `project` if the package name differs).
`nocomment-linter` merges sibling `PYPROJECT.toml`
`[tool.nocomment-linter]` into repo-root `pyproject.toml`; adapt `tests/**`
to the detected test root and preserve existing conflicting values until the
user approves a change.

### Review

Two generated skills and one sub-agent, built from the review rules (see
**Rules: context and review**): `python-review-tests` for test changes and
`python-review-code` for everything else — architecture and layer boundaries,
external-system adapters, and the general conventions. Each skill indexes its
rules with what each rule applies to and where that rule's text and context rule
are installed; each paired rule has exactly one reviewer, so a rule is checked by
one skill only. Companion skills such as `python-stdlib-first-review` and `sqlalchemy`
are listed next to the rules. The `python-review` agent is only a short pointer that picks
the skill a change needs — code, tests, or both. Install the skills with any rule
bundle; they are safe to install without a matching rule because the skill
instructions say to review only rules whose context rule exists under
`.cursor/rules/`.

| ID | Name | Kind | Summary | Upstream | Install from |
|---|---|---|---|---|---|
| `python-review-code` | Code review | installable | Review a production-code change: layer boundaries, adapters, async correctness, resources, errors, settings, logging, and tooling hygiene | https://github.com/pavelmaksimov/python-harness | Generated: `harnesses/skills/python-review-code/` → `.cursor/skills/python-review-code/`. Regenerate with `tools/build_review_skills.py` — never edit the skill by hand |
| `python-review-tests` | Tests review | installable | Review added or changed tests: scenario shape, test boundaries, fixtures, factories, frozen time, and suite placement | https://github.com/pavelmaksimov/python-harness | Generated: `harnesses/skills/python-review-tests/` → `.cursor/skills/python-review-tests/`. Regenerate with `tools/build_review_skills.py` — never edit the skill by hand |
| `python-review` | Review agent | installable | Thin sub-agent that loads the review skill a change needs — `python-review-code` for production code, `python-review-tests` for tests, both for a mixed change | https://github.com/pavelmaksimov/python-harness | `harnesses/agents/python-review/python-review.md` → `.cursor/agents/python-review.md` |

The review skills are generated from the catalog's own review files, so
the catalog copies are never edited in place: change
`harnesses/rules/<owner>/review/<id>.md` and re-run the generator. The
`python-review` agent is authored; edit
`harnesses/agents/python-review/python-review.md` directly. Each rule's text
installs with the rule, under `.cursor/harness-rules/<owner>/review/<id>.md`, so a
project reviews against its own installed subset.

## Install the setup skill globally

Copy the [setup skill](skills/setup-python-harness/SKILL.md) from the release into
`~/.cursor/skills/setup-python-harness/SKILL.md`. Compare any existing copy before replacing it.
Then ask the agent to run `setup-python-harness` in any Python repository.

## License

[MIT](LICENSE)

Third-party skills keep their upstream licenses and attributions where applicable.
