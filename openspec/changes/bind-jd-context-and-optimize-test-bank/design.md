## Context

The current fixture bank is used as both the mock data source and the evaluation/test bank. Resume fixtures contain a `profile` field that often embeds expected judgments such as "high match", "skill mismatch", or "salary inversion". JD fixtures are structured but incomplete: several records lack descriptions and benefits, and JD context is not consistently carried through candidate message events into the Agent session.

The runtime already has useful seams for this change:

- `CandidateStore` loads `resumes.yaml` and `jds.yaml`, and resumes already have `target_jd`.
- WebSocket candidate messages are relayed from the web server to the Agent process.
- `SessionState.profile` is loaded from `profile.json` and already contributes `jd_info` to the skill context in `Agent.turn()`.
- `memory.jsonl` is append-only and already supports structured JSON entries.

This change turns fixtures into factual inputs and makes JD context a first-class session fact.

## Goals / Non-Goals

**Goals:**

- Make every JD fixture complete enough for screening, communication, and interview context.
- Refactor resume fixtures so Agent-visible data is factual candidate information, not precomputed profile judgment.
- Keep test-only scenario labels separate from Agent-visible data.
- Bind each candidate to a JD during the test phase using fixture data.
- Relay `jd_id` on candidate message events.
- Let the Agent load full JD details from its local JD fixture mirror by `jd_id`.
- Persist structured JD context in `profile.json` and append a structured memory entry when the JD binding is first established or changes.

**Non-Goals:**

- Integrating with a real BOSS API or remote JD service.
- Building a multi-JD candidate application flow.
- Replacing the existing YAML fixture loader with a database.
- Generating the Agent-derived candidate profile in this change; this change only ensures the factual inputs are present and separated from test metadata.

## Decisions

### Use fixture binding for test-stage candidate-to-JD mapping

The first implementation SHALL use the existing `target_jd` value, or a compatible `jd_binding.jd_id` field if added, as the static test binding between each candidate and one JD.

Alternative considered: store the binding in a separate mapping file. That would make binding explicit, but it adds another fixture file before the domain model needs it. Keeping the binding with the candidate fixture is simpler and matches the current data.

### Agent reads full JD locally by `jd_id`

Candidate events SHALL carry `jd_id`, but the Agent SHALL load the full JD from its local `jds.yaml` mirror. The event MAY include server-side JD summary or version metadata later, but local lookup remains the source for Agent context during the mock phase.

Alternative considered: send the full JD snapshot in every event. That is easier to reason about in isolation, but bloats payloads and makes consistency dependent on event construction. `jd_id` plus local lookup keeps the turn payload small and makes the Agent context deterministic in tests.

### Persist JD context in both profile and memory

`profile.json` SHALL hold the latest structured JD context for fast context injection. `memory.jsonl` SHALL receive a structured `jd_context` system entry only when a JD is first bound or the bound `jd_id` changes.

Alternative considered: only use `profile.json`. That would satisfy current-turn context but would lose the audit trail of which JD context entered the conversation. Writing structured memory preserves traceability without repeating large JD blobs every turn.

### Keep test metadata out of Agent context

Resume fixture labels such as expected match level, scenario, or hidden risks SHALL live under `test_meta` and SHALL NOT be included in `get_resume()`, skill context, or prompt-visible candidate info.

Alternative considered: keep `profile` and tell skills to ignore labels. That is brittle because prompt-visible labels become answer hints. A structural separation is cleaner and testable.

### Preserve compatibility during fixture migration

Runtime readers SHALL support the current top-level resume structure while allowing the new `candidate_info` shape. Existing tests that rely on `basic.name`, `education`, `experience`, `skills`, and `target_jd` should continue to work during migration.

Alternative considered: switch fixtures to the new schema in one breaking edit. That is cleaner long-term but increases blast radius. A compatibility layer lets implementation and data migration proceed safely.

## Risks / Trade-offs

- Fixture schema drift -> Add validation tests for required JD fields, required candidate info fields, and Agent-invisible `test_meta`.
- JD context duplication between `profile.json` and `memory.jsonl` -> Make profile the latest fast lookup and memory the append-only audit trail.
- Stale or mismatched `jd_id` in client payload -> Server SHALL derive or validate `jd_id` from candidate binding before relaying to Agent.
- Large JD memory entries -> Append full structured JD only on initial bind or change; inject current JD through `profile.json` each turn.
- Backward compatibility hiding migration bugs -> Add tests for both existing `target_jd` and new `jd_binding.jd_id` forms until the old form is retired.

## Migration Plan

1. Add fixture validation tests that describe the desired JD and resume shapes.
2. Extend `CandidateStore` to expose full JD data and resolve candidate JD binding from `jd_binding.jd_id` or `target_jd`.
3. Update server relay so candidate messages include the resolved `jd_id`.
4. Update Agent client/runtime pre-turn handling to load local JD by `jd_id`, update `profile.json`, and append structured memory idempotently.
5. Normalize JD fixtures to fill missing descriptions, benefits, and core requirement fields.
6. Migrate resume fixtures toward `candidate_info`, contact details, job intentions, month-precision education/work dates, factual achievements, and isolated `test_meta`.
7. Run the fast test suite and adjust compatibility readers until existing behavior remains stable.
