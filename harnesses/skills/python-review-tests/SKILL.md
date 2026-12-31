---
name: python-review-tests
description: MUST USE for reviewing a change against the tests rules — pytest scenario shape, test boundaries, fixtures, factories, and time control.
---

# Tests review

Load this skill when the change adds or edits tests, fixtures, or factories, or changes production code that existing tests cover.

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
| `python-freezegun` | Deterministic time tests and correct clock freezing for async code | `.cursor/harness-rules/python-freezegun/review/python-freezegun.md` | `.cursor/rules/python-freezegun/python-freezegun.mdc` |
| `python-polyfactory` | Factory definitions, explicit test data, and ORM factory requirements | `.cursor/harness-rules/python-polyfactory/review/python-polyfactory.md` | `.cursor/rules/python-polyfactory/python-polyfactory.mdc` |
| `python-tests` | Pytest scenario clarity, test boundaries, fixture use, and suite placement | `.cursor/harness-rules/python-tests/review/python-tests.md` | `.cursor/rules/python-tests/python-tests.mdc` |
