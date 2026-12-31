---
description: MUST USE for reviewing deterministic time tests and correct clock freezing for async code.
id: python-freezegun
reviewer: tests
---

# Frozen time — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-freezegun/python-freezegun.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] `freezegun` is used only in tests that assert on dates, expiry, cutoffs, or schedules.
- [ ] The stopped UTC instant is declared in the test; tests advance with `move_to` or `tick`, not sleeps or `tick=True`.
- [ ] Production code reads time inside the function under test rather than capturing a default argument at import time.
- [ ] Async tests set `real_asyncio=True` and retain real event-loop monotonic time.
- [ ] No test patches `datetime`, `date`, or `time`.
