## 1. Fixture Validation

- [x] 1.1 Add tests that validate every JD fixture has title, department, location, structured salary range, requirements, description, and benefits.
- [x] 1.2 Add tests that validate every resume fixture has Agent-visible candidate facts: name, contact details, current location/status, job intention, education, experience or projects, skills, and JD binding.
- [x] 1.3 Add tests that validate resume test metadata is separated under `test_meta` and is not returned by Agent-visible resume APIs.
- [x] 1.4 Add tests that validate every candidate JD binding resolves to exactly one existing JD.

## 2. Candidate Store and Fixture Compatibility

- [x] 2.1 Add a `CandidateStore` helper to resolve candidate JD binding from `jd_binding.jd_id` with fallback to existing `target_jd`.
- [x] 2.2 Update `CandidateStore.get_target_jd()` or add an equivalent method so candidate-bound JD lookup returns the full structured JD.
- [x] 2.3 Update `CandidateStore.get_resume()` to support the new `candidate_info` structure while preserving compatibility with the current top-level resume fields.
- [x] 2.4 Ensure candidate list/session views can expose the bound `jd_id` or bound JD title without exposing test-only metadata.

## 3. Candidate Message JD Relay

- [x] 3.1 Update the web chat `hr_input` relay path so `candidate_msg.payload` includes the candidate's resolved `jd_id`.
- [x] 3.2 Validate any client-supplied `jd_id` against the candidate binding before relaying to the Agent.
- [x] 3.3 Add WebSocket relay tests covering missing, matching, and mismatched `jd_id` payloads.

## 4. Agent Local JD Loading

- [x] 4.1 Add Agent-side local JD lookup by `jd_id` using the local fixture mirror.
- [x] 4.2 Load and attach the full structured JD to `state.profile["jd"]` before skill execution.
- [x] 4.3 Ensure `Agent.turn()` injects the full structured JD into `ctx["jd_info"]`.
- [x] 4.4 Add Agent/runtime tests proving a candidate message with `jd_id` produces skill context containing title, location, salary range, requirements, description, and benefits.

## 5. Structured JD Memory Persistence

- [x] 5.1 Persist the latest structured JD context in `sessions/<cid>/profile.json`.
- [x] 5.2 Append a structured `jd_context` system entry to `memory.jsonl` on first JD bind.
- [x] 5.3 Make JD memory writes idempotent so unchanged `jd_id` does not append duplicate full JD entries.
- [x] 5.4 Append a new `jd_context` memory entry when the active `jd_id` changes.
- [x] 5.5 Add memory tests covering first bind, unchanged bind, changed bind, and profile reload behavior.

## 6. Test Bank Data Migration

- [x] 6.1 Normalize all JD fixtures to include complete core recruiting fields and non-empty descriptions/benefits.
- [x] 6.2 Refactor resume fixtures toward `candidate_info` with contact details, job intention, month-precision education/work dates, factual achievements, projects, skills, and optional additional information.
- [x] 6.3 Remove or isolate judgmental profile labels from Agent-visible resume data; place scenario and expected-match hints under `test_meta`.
- [x] 6.4 Preserve or migrate JD binding for every candidate using `jd_binding.jd_id` while maintaining compatibility with `target_jd` until readers are updated.

## 7. Verification

- [x] 7.1 Run `python -m pytest -m "not slow and not requires_api_key"` and fix regressions.
- [x] 7.2 Manually smoke test the web console candidate message flow and confirm relayed Agent events include the bound `jd_id`.
- [x] 7.3 Inspect one generated session directory and confirm `profile.json` contains structured JD context and `memory.jsonl` has one `jd_context` entry.
