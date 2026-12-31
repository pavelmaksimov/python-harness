---
description: MUST USE for reviewing selection of reusable infrastructure helpers and their companion guidance.
id: python-libs
reviewer: code
---

# Python libraries — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-libs/python-libs.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] The caller uses the matching shared helper when its need matches a catalog row, and the referenced rule is installed in the target repository.
- [ ] The implementation template is consulted only when adding, adapting, or reviewing the helper itself.
- [ ] A state machine is not introduced for independent flags or a lifecycle without a meaningful transition graph.
- [ ] Speech dependencies and byte-based Telegram voice handling match the selected integration.
