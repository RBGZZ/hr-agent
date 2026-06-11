## ADDED Requirements

### Requirement: Store resolves candidate JD binding

`CandidateStore` SHALL resolve the JD binding for a candidate from fixture data. During migration it SHALL support `jd_binding.jd_id` and the existing `target_jd` field, with `jd_binding.jd_id` taking precedence when both are present.

#### Scenario: Resolve binding from new field
- **WHEN** a candidate fixture contains `jd_binding.jd_id`
- **THEN** `CandidateStore` SHALL return that value as the candidate's bound `jd_id`

#### Scenario: Resolve binding from legacy field
- **WHEN** a candidate fixture does not contain `jd_binding.jd_id` but contains `target_jd`
- **THEN** `CandidateStore` SHALL return `target_jd` as the candidate's bound `jd_id`

### Requirement: Store returns full JD details

`CandidateStore` SHALL provide a full JD lookup by `jd_id` for Agent/local runtime use. The returned JD SHALL include all Agent-visible recruiting fields from the fixture, not only title, department, and salary range.

#### Scenario: Full JD lookup
- **WHEN** `CandidateStore.get_jd("jd_01")` is called
- **THEN** the returned value SHALL include title, department, location, salary range, requirements, description, and benefits

### Requirement: Store exposes bound candidate JD details

`CandidateStore` SHALL provide a candidate-bound JD lookup that returns the full JD associated with that candidate's resolved `jd_id`.

#### Scenario: Candidate target JD is complete
- **WHEN** the runtime requests the bound JD for `resume_01`
- **THEN** the returned JD SHALL include the resolved `id`
- **AND** the returned JD SHALL include the same full details as `get_jd(id)`

#### Scenario: Unknown candidate has no bound JD
- **WHEN** the runtime requests the bound JD for an unknown candidate
- **THEN** the store SHALL return an empty object or explicit not-found result without raising an unhandled exception
