## ADDED Requirements

### Requirement: Profile stores latest structured JD context

`profile.json` SHALL store the latest bound JD context for the candidate session under a structured field such as `jd`. The stored JD SHALL include the resolved `id` and full Agent-visible JD details.

#### Scenario: Profile persists JD context
- **WHEN** a candidate turn binds `jd_01`
- **THEN** `sessions/<cid>/profile.json` SHALL contain structured JD data for `jd_01`

#### Scenario: Profile JD is reused on next turn
- **WHEN** the same candidate's next turn is loaded
- **THEN** `SessionState.profile.jd` SHALL be available without recomputing it from memory entries

### Requirement: Memory records structured JD context

`memory.jsonl` SHALL append a structured system entry when a JD context is first bound or when the active `jd_id` changes. The entry SHALL have a type such as `jd_context` and SHALL include the structured JD data.

#### Scenario: First JD bind writes memory
- **WHEN** a session first binds to `jd_01`
- **THEN** `memory.jsonl` SHALL contain a system entry with `type=jd_context`
- **AND** the entry SHALL include `jd.id=jd_01`

#### Scenario: Unchanged JD is not duplicated
- **WHEN** a later turn uses the same `jd_id`
- **THEN** `memory.jsonl` SHALL NOT append another full `jd_context` entry for the unchanged JD

#### Scenario: Changed JD writes new memory
- **WHEN** a session's active `jd_id` changes from `jd_01` to `jd_02`
- **THEN** `memory.jsonl` SHALL append a new `jd_context` system entry for `jd_02`

### Requirement: JD context is separate from candidate profile judgment

The persisted JD context SHALL contain job facts only. Agent-derived candidate profile judgments such as match level, strengths, concerns, and next actions SHALL NOT be stored as JD context.

#### Scenario: JD memory excludes candidate judgment
- **WHEN** a `jd_context` memory entry is written
- **THEN** it SHALL include job facts
- **AND** it SHALL NOT include candidate fit level, strengths, concerns, or recommendation
