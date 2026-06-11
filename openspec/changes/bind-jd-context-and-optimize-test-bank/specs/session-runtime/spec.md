## ADDED Requirements

### Requirement: Candidate events carry bound JD id

Candidate message events SHALL include the candidate's bound `jd_id` in `event.payload`. If the client does not provide `jd_id`, the server SHALL resolve it from the candidate fixture binding before relaying the event to the Agent.

#### Scenario: Candidate message includes JD id
- **WHEN** a candidate message for `resume_01` is relayed to the Agent
- **THEN** the event payload SHALL include `jd_id` equal to the candidate's resolved binding

#### Scenario: Missing client JD id is supplemented
- **WHEN** the web console sends a candidate message without `jd_id`
- **THEN** the server SHALL add the candidate's resolved `jd_id` before relaying the event

### Requirement: Server validates candidate JD id

The server SHALL validate any client-supplied `jd_id` against the candidate's fixture binding. A mismatched `jd_id` SHALL NOT be relayed as the active JD context for that candidate.

#### Scenario: Mismatched JD id is rejected or corrected
- **WHEN** the client sends `jd_id=jd_02` for a candidate bound to `jd_01`
- **THEN** the server SHALL reject the message or replace the payload `jd_id` with `jd_01`
- **AND** the Agent SHALL NOT receive `jd_02` as that candidate's active JD

### Requirement: Agent loads local JD by id before skill execution

Before each Agent turn that has a bound `jd_id`, the Agent side SHALL load the full JD from its local JD fixture mirror and make it available in the session profile.

#### Scenario: Local JD is loaded for turn context
- **WHEN** the Agent receives a `candidate_msg` event with `payload.jd_id=jd_01`
- **THEN** it SHALL load `jd_01` from local JD data before running the skill
- **AND** `state.profile.jd` SHALL contain the full structured JD

### Requirement: Skill context includes structured JD info

The Agent skill context SHALL include the full structured JD under `ctx.jd_info` whenever the session has a bound JD.

#### Scenario: Skill sees JD information
- **WHEN** a screen-stage skill runs for a candidate bound to `jd_01`
- **THEN** the skill context SHALL include `jd_info.id=jd_01`
- **AND** `jd_info` SHALL include title, location, salary range, requirements, description, and benefits
