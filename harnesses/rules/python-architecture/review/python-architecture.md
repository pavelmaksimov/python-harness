---
description: MUST USE for reviewing Python module placement, layer boundaries, and architecture checks.
id: python-architecture
reviewer: code
---

# Layer boundaries — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-architecture/python-architecture.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] Trace every changed module to its owning layer and verify imports flow toward lower layers; domain modules must not reach adapters or frameworks.
- [ ] Each replacement preserves the caller's contract for results, errors and state changes. Database guarantees have integration coverage.
- [ ] For shared code, identify its concrete consumers and confirm it belongs in the appropriate `base/` directory rather than a feature component.
- [ ] Run `uv run la-linter project` (replace `project` with the configured package root when needed) and report the result.
- [ ] When domain-type rules apply, run only the skill-selected checks and paths; do not expand their scope by assumption.
