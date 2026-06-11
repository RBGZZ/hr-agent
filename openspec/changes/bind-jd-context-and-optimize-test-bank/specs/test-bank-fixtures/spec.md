## ADDED Requirements

### Requirement: JD fixtures contain complete recruiting fields

Each JD fixture SHALL provide Agent-visible factual job information with `id`, `title`, `department`, `location`, `salary_range`, `requirements`, `description`, and `benefits`. `requirements` SHALL include education requirement, minimum experience years, must-have skills, and nice-to-have skills.

#### Scenario: JD fixture validation passes
- **WHEN** the fixture validation loads `tests/test_data/fixtures/jds.yaml`
- **THEN** every JD SHALL include the required recruiting fields
- **AND** each JD SHALL have a non-empty description and at least one benefit

#### Scenario: JD salary range is structured
- **WHEN** a JD is loaded from the fixture bank
- **THEN** `salary_range` SHALL include numeric `min` and `max` values
- **AND** `min` SHALL be less than or equal to `max`

### Requirement: Resume fixtures contain factual candidate information

Each resume fixture SHALL expose Agent-visible candidate facts rather than precomputed match judgment. Agent-visible candidate facts SHALL include name, contact details, current location/status, job intention, education background, professional experience or project experience, and skills.

#### Scenario: Resume fixture validation passes
- **WHEN** the fixture validation loads `tests/test_data/fixtures/resumes.yaml`
- **THEN** every resume SHALL include the required candidate information fields
- **AND** every resume SHALL include either work/internship experience or project experience

#### Scenario: Education uses month precision
- **WHEN** a resume education entry is loaded
- **THEN** it SHALL include start and end dates with month precision

### Requirement: Test-only metadata is separated from Agent-visible data

Scenario labels, expected match levels, hidden risks, and other evaluation hints SHALL be stored only under `test_meta` or an equivalent test-only namespace. Runtime candidate resume/context APIs SHALL NOT inject test-only metadata into Agent-visible context.

#### Scenario: Agent resume excludes test metadata
- **WHEN** the Agent retrieves a candidate resume for screening
- **THEN** the returned candidate information SHALL NOT include `test_meta`
- **AND** the returned content SHALL NOT include expected match labels as candidate facts

### Requirement: Candidate fixtures bind to JD by id

Each resume fixture SHALL bind the candidate to exactly one JD for the test phase. The binding SHALL be represented by `jd_binding.jd_id` or by the existing compatible `target_jd` field during migration.

#### Scenario: Candidate binding resolves to an existing JD
- **WHEN** the fixture validation checks a resume's JD binding
- **THEN** the resolved `jd_id` SHALL exist in `jds.yaml`

#### Scenario: Candidate has one active test JD
- **WHEN** a candidate fixture is loaded
- **THEN** the test binding SHALL resolve to one and only one active `jd_id`
