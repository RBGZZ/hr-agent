## ADDED Requirements

### Requirement: Web console relays candidate messages with JD binding

When the web console sends a candidate message through `hr_input`, the server SHALL relay a `candidate_msg` event to the Agent containing the candidate's resolved bound `jd_id`.

#### Scenario: WebSocket relay includes JD id
- **WHEN** `/ws/chat/resume_01` receives `hr_input`
- **THEN** the server SHALL relay a `candidate_msg` event to `/ws/agent`
- **AND** the relayed event payload SHALL include `jd_id` for `resume_01`

### Requirement: Web console does not trust arbitrary client JD id

If the web console or client provides a `jd_id`, the server SHALL validate it against the candidate binding before relaying the Agent event.

#### Scenario: Client-supplied JD id is validated
- **WHEN** `/ws/chat/resume_01` receives `hr_input` with a mismatched `jd_id`
- **THEN** the server SHALL NOT relay that mismatched `jd_id` as active context

### Requirement: Test bank view can display bound JD information

The Test Bank panel SHALL be able to display each candidate's bound JD identity using the server's candidate/JD fixture data.

#### Scenario: Candidate row has bound JD
- **WHEN** the Test Bank panel loads candidates
- **THEN** each candidate row SHALL have access to the candidate's bound `jd_id` or bound JD title for display/debugging
