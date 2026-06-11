## Why

The current test bank mixes candidate facts with pre-judged profile labels such as match level, risk, and salary mismatch, which weakens the Agent's ability to independently construct candidate profiles. JD data is also incomplete and not consistently bound into the Agent session context, so candidate conversations can proceed without a reliable job context.

This change makes the test bank a source of factual inputs and makes JD binding an explicit, structured part of every candidate session.

## What Changes

- Normalize JD fixtures so every JD includes core recruiting fields: title, city, salary range, experience requirement, education requirement, job description, benefits, skill requirements, and interview process where applicable.
- Refactor resume fixtures from pre-labeled "candidate profiles" into factual candidate information, including contact details, job intention, education, work or internship experience, projects, skills, and optional supplementary information.
- Move scenario labels and expected match hints into test-only metadata that is not injected into Agent context.
- Bind every test candidate to a JD by `jd_id` during the test phase, using existing fixture data as the binding source.
- Include the bound `jd_id` in candidate message events sent from the web console/server path to the Agent.
- Have the Agent use `jd_id` to read full JD information from its local JD fixture mirror and inject that structured JD into the skill context.
- Persist structured JD context into the session memory/profile layer, with idempotent writes so unchanged JD context is not appended repeatedly.
- Keep candidate profile construction as Agent-derived output based on candidate facts, JD facts, conversation, and interview feedback.

## Capabilities

### New Capabilities

- `test-bank-fixtures`: Defines factual JD and resume fixture requirements, candidate-to-JD binding, and separation between Agent-visible facts and test-only metadata.

### Modified Capabilities

- `candidate-store`: Add requirements for complete JD retrieval and static candidate-to-JD binding from fixtures.
- `session-runtime`: Add requirements for candidate events carrying `jd_id`, Agent-side local JD lookup, and skill context injection.
- `layered-memory`: Add requirements for persisting structured JD context in `profile.json` and `memory.jsonl`.
- `web-test-console`: Add requirements for relaying candidate messages with the bound `jd_id`.

## Impact

- Affected fixtures: `tests/test_data/fixtures/jds.yaml`, `tests/test_data/fixtures/resumes.yaml`.
- Affected runtime: `src/runtime/agent.py`, `src/runtime/session_store.py`, `src/agent_client/main.py`.
- Affected server/UI path: `src/web/server.py`, `src/web/static/index.html` if the UI needs to expose or pass the bound JD.
- Affected data access: `src/tools/datastore.py` JD retrieval and candidate listing/session views.
- Affected tests: fixture validation, datastore JD binding, WebSocket relay payloads, Agent context injection, and structured memory persistence.
