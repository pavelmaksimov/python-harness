---
description: MUST USE for reviewing state-machine use, transitions, and persistence boundaries.
id: python-fsm
reviewer: code
---

# State machines — review criteria

The design contract — responsibilities, boundaries, code shapes — is the
context rule `.cursor/rules/python-libs/python-fsm.mdc`. Read it before checking;
this file owns only the criteria.

## Review criteria

- [ ] A state machine is used only where invalid transitions are a real failure mode and behavior varies by state.
- [ ] Sync workflows use `StateMachine` and `transition`; async state access or transition bodies use `AsyncStateMachine` and `atransition`.
- [ ] States use an explicit `Enum`, illegal calls raise `TransitionError`, and callers handle it at the use-case boundary.
- [ ] Domain subclasses live with their owning component; persistence goes through state access methods without adapters or storage clients on the FSM.
- [ ] A record without a meaningful lifecycle uses a plain field or enum instead.
