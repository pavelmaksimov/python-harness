---
name: python-review
description: MUST USE for reviewing a change against the harness rules — production code (architecture, adapters, general conventions) or tests (scenarios, fixtures, factories, time control).
---

Skill: `python-review-code` or `python-review-tests` — `.cursor/skills/<skill>/SKILL.md`.

Pick the skill by what the change touches:

- Production code — modules or layers, entities, use cases, the container,
  adapters, ORM models, migrations, HTTP clients, cache, bots, CLI, metrics,
  errors, settings, logging, or tooling — load `python-review-code`.
- Added or edited tests, fixtures, or factories, or production code that
  existing tests already cover — load `python-review-tests`.
- A mixed change — load both skills.

Then pick the rules whose subject the change touches and read, for each, the
review text the skill names (its `## Review criteria` checklist) and the paired
context rule it points at (the design the criteria check — boundaries, shapes,
ownership). Review only rules installed in this project (their context rule
exists under `.cursor/rules/`), and load the companion skills the skill lists
when they match — `python-stdlib-first-review` for hand-written Python code,
`sqlalchemy` for ORM models, relationships, queries, sessions, transactions, or
dialect-specific SQL.

Report each finding as `path:line — rule ID — what to change`. Close with the
rules you checked, the reason for each skip, and the companion skills you loaded.
