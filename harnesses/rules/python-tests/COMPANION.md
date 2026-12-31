# python-tests companion patches

Apply after copying harness rules to the target repo. Patch only IDs the user approved.
Skip every block for a harness that was not installed. Merges are idempotent: update
an existing section, fixture or pointer row in place; never append duplicates. Do not copy this file to the target.

Source: catalog `harnesses/rules/python-tests/`. Targets: the installed context rules
`.cursor/rules/python-tests/python-tests.mdc` and, for the `python-coverage`
block only, `.cursor/rules/python-workflow/python-workflow.mdc`
(plus `tests/conftest.py` / `tests/factories.py` as noted). Every patch below hits a
single file — the installed context rule `.cursor/rules/<owner>/<id>.mdc` of the rule
it patches. Context rules install with every rules bundle, so the patches apply
whether or not the review band was taken.

## `python-polyfactory`

Copy `python-polyfactory/FACTORIES.md` → `tests/factories.py` if missing (merge).
Factory rules stay in the separately installed `.cursor/rules/python-polyfactory/python-polyfactory.mdc`; do not duplicate them
in `.cursor/rules/python-tests/python-tests.mdc`.

When `python-sqlalchemy` and `python-db-sessions` are approved, also copy
`FACTORIES_ORM.md` beside the Polyfactory rule and merge its template into
`tests/factories.py`.

## `python-freezegun`

When approved, install the rule dir only (no body patch beyond the pointer table).

Patch `.cursor/rules/python-tests/python-tests.mdc` — after the patch-linter pairing line, add:

```markdown
Freeze "now" with `python-freezegun` (`freeze_time`), not `patch(datetime)`.
```

## `python-db-sessions`

When `python-db-sessions` and `python-sqlalchemy` are approved, merge sibling
`CONFTEST_DATABASE.md` into `tests/conftest.py` if missing (merge).

Patch `.cursor/rules/python-tests/python-tests.mdc`:

1. In the **Modular** bullet, extend its existing local-testcontainer exception (preserving other selected companions) with:

```markdown
 Testcontainers Postgres via `database_session` is allowed here.
```

2. Append before **Companion harnesses**:

```markdown
## Database tests

Session-scoped Testcontainers Postgres; per-test `Database` with one transaction and rollback
(see `CONFTEST_DATABASE.md`). Put row data in the test (or a factory `create_async` while
`database_session` is active — `python-polyfactory` when installed), not in the DB fixture.
The fixture closes the adapter's pool after each test.
```

## `python-redis`

When approved, merge the **Test fixtures** block from `python-redis/CACHE.md` into
`tests/conftest.py` if missing (merge).

Patch `.cursor/rules/python-tests/python-tests.mdc`:

1. In the **Modular** bullet, extend its existing local-testcontainer exception (preserving other selected companions) with:

```markdown
 Testcontainers Redis via `python-redis` is allowed here.
```

2. Append before **Companion harnesses** (after **Database tests** when that section exists):

```markdown
## Cache tests

Session-scoped Testcontainers Redis; `flushdb` per test (fixtures in `python-redis` / `CACHE.md`).
After a host override, `redis_client.cache_clear()`.
```

## `python-coverage`

Optional harness — apply this whole block only when the user approves it.
When not approved: no pointer-table row in `.cursor/rules/python-tests/python-tests.mdc`, no workflow
patch, no config merge.

When approved:

1. Install the skill dir (`SKILL.md` → `.cursor/skills/python-coverage/`). The
   sibling `PYPROJECT.md` stays catalog-side: merge its `[tool.coverage.*]`
   tables into repo-root `pyproject.toml` if missing (merge; ask before
   replacing existing tables). Add `uv add --dev pytest-cov`; add
   `uv add --dev diff-cover` only when the user picks diff mode (legacy
   baseline); no diff-cover config table exists — the skill passes CLI flags.
2. Patch `.cursor/rules/python-tests/python-tests.mdc` — add/update this row under **Companion harnesses**:

   `| Coverage gate | python-coverage | Installed skill owns the mode and commands; configuration is in pyproject.toml |`

   Keep template paths out of the installed pointer; `PYPROJECT.md` is catalog-side.
3. Append to `.cursor/rules/python-workflow/python-workflow.mdc`:

```markdown
## Coverage gate after a task

For a task that changed Python modules under the actual package root, use the
coverage skill in the post-task test run (reuse that result; do not duplicate the suite):

1. Run `.cursor/skills/python-coverage/` (`python-coverage`): pytest with
   coverage on the modular suite, gated per its mode (`fail_under`, or
   `diff-cover` over changed lines).
2. If the gate fails, close the reported gaps with tests first — the skill's
   workflow defines how.

Report the active mode and both test/coverage outcomes. A failed or unavailable
gate remains a reported validation blocker; do not claim it passed. If the skill is not installed, skip
this step.
```

Without approval nothing is appended to `.cursor/rules/python-workflow/python-workflow.mdc` — the rule stays
as shipped.

## `di-linter`

When approved, follow `di-linter/SKILL.md` — after the patch-linter pairing line in `.cursor/rules/python-tests/python-tests.mdc`, add:

```markdown
Pair with `di-linter` (DI002).
```
