# Split Conversation & Scoring Agents — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split the single LangGraph agent into two independently-triggered graphs — a real-time conversation agent and a pure interview-scoring agent — sharing one source-of-truth store, so the full pipeline (chat → schedule → interview record → score → stage advance → HR review) works end-to-end.

**Architecture:** Two compiled graphs in one FastAPI process. `CandidateStore` is promoted to the source of truth for stage / scores / interview records (interface-backed). The conversation graph drops all interview nodes; a new interview graph consumes an `InterviewRecord` and writes back via a pure `next_stage()` rule. Feedback loop is pull-mode (scorer only writes store); offer/rejection are human-gated.

**Tech Stack:** Python 3.11, LangGraph, FastAPI + WebSocket, PyYAML, pytest (mock provider for determinism). No new pip dependencies.

**MVP scope:** reuse existing `provider.score_candidate`; reuse existing `eliminated` stage (no new stages); `interview_sim` becomes a dev-only record source; no real-interviewer submission UI.

---

## File Structure

**New files:**
- `src/pipeline/__init__.py` — package marker
- `src/pipeline/rules.py` — pure `next_stage(stage, verdict)` transition rule
- `src/tools/interview_source.py` — dev-only source: generate an `InterviewRecord` (sim or canned) and save to store
- `src/graph/interview_graph.py` — compiled interview scoring graph + streaming
- `src/graph/nodes/interview/__init__.py` — package marker
- `src/graph/nodes/interview/ingest_record.py` — load + validate `InterviewRecord` into state
- `src/graph/nodes/interview/score.py` — score the record (reuse `provider.score_candidate`) → score + verdict
- `src/graph/nodes/interview/report.py` — build report, apply `next_stage`, write back to store
- `tests/test_store_truth.py`, `tests/test_pipeline_rules.py`, `tests/test_interview_graph.py`, `tests/test_rest_api.py`, `tests/test_e2e_split.py`

**Modified files:**
- `src/tools/datastore.py` — add `InterviewRecord`, `Store` protocol, stage/record/score/report read-write
- `src/graph/state.py` — add `interview_record`, `verdict`, `report` fields
- `src/graph/nodes/entry.py` — read stage authoritatively from store
- `src/graph/nodes/scores/resume_score.py` — persist stage to store
- `src/graph/nodes/workflows/interview_invite_workflow.py` — persist stage to store
- `src/graph/graph.py` — remove 3 interview nodes/edges; update `ALL_NODES`; generalize streaming
- `src/graph/nodes/scene_router.py` — remove tech/hr forced-sim routing; fix `SCENE_TO_WORKFLOW`
- `src/web/server.py` — score endpoint + mock-interview endpoint + store read APIs
- `src/web/static/index.html` — dynamic Trace, interview ops, score card, stage badges, HR review

**Removed from conversation graph (relocated, not deleted as files yet):** `interview_sim_workflow`, `interview_feedback_workflow`, `scores/interview_score` are no longer wired into the conversation graph. The scoring logic moves to `graph/nodes/interview/score.py`.

---

## Part 1: Storage Foundation (source of truth)

### Task 1.1: `InterviewRecord` + store read/write methods

**Files:**
- Modify: `src/tools/datastore.py`
- Test: `tests/test_store_truth.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_store_truth.py
"""CandidateStore as source of truth: stage, records, scores, reports."""
from tools.datastore import CandidateStore, InterviewRecord


def _store():
    return CandidateStore()


def test_get_set_stage_roundtrip():
    s = _store()
    assert s.get_stage("resume_01") == "new_greeting"   # default
    s.set_stage("resume_01", "tech_interview")
    assert s.get_stage("resume_01") == "tech_interview"


def test_interview_record_roundtrip():
    s = _store()
    rec = InterviewRecord(candidate_id="resume_01", interview_id="int_x",
                          interview_type="tech",
                          transcript=[{"role": "assistant", "content": "Q?"}])
    s.save_interview_record(rec)
    got = s.get_interview_record("resume_01", "int_x")
    assert got is not None
    assert got.interview_type == "tech"
    assert got.has_content() is True


def test_record_has_content_requires_transcript_or_feedback():
    empty = InterviewRecord(candidate_id="c", interview_id="i", interview_type="tech")
    assert empty.has_content() is False
    with_fb = InterviewRecord(candidate_id="c", interview_id="i", interview_type="hr",
                              feedback={"overall": "good"})
    assert with_fb.has_content() is True


def test_scores_and_report_roundtrip():
    s = _store()
    s.save_score("resume_01", "tech_interview", {"score": 80, "verdict": "pass"})
    s.save_report("resume_01", "tech_interview", "扎实")
    assert s.get_scores("resume_01")["tech_interview"]["score"] == 80
    assert s.get_report("resume_01", "tech_interview") == "扎实"
```

Run: `python -m pytest tests/test_store_truth.py -v`
Expected: FAIL — `ImportError: cannot import name 'InterviewRecord'`

- [ ] **Step 2: Implement `InterviewRecord` + store methods**

Add near the top of `src/tools/datastore.py` (after the existing imports), and the methods inside `CandidateStore`:

```python
# src/tools/datastore.py  — add after imports
from dataclasses import dataclass, field
from typing import Protocol, Optional


@dataclass
class InterviewRecord:
    candidate_id: str
    interview_id: str
    interview_type: str            # "tech" | "hr"
    transcript: list[dict] = field(default_factory=list)
    feedback: dict = field(default_factory=dict)
    ratings: dict = field(default_factory=dict)

    def has_content(self) -> bool:
        return bool(self.transcript or self.feedback)

    def to_dict(self) -> dict:
        return {
            "candidate_id": self.candidate_id, "interview_id": self.interview_id,
            "interview_type": self.interview_type, "transcript": self.transcript,
            "feedback": self.feedback, "ratings": self.ratings,
        }


class Store(Protocol):
    """Source-of-truth contract — in-memory now, swappable for a DB later."""
    def get_stage(self, cid: str) -> str: ...
    def set_stage(self, cid: str, stage: str) -> None: ...
    def save_interview_record(self, rec: InterviewRecord) -> None: ...
    def get_interview_record(self, cid: str, iid: str) -> Optional[InterviewRecord]: ...
    def save_score(self, cid: str, round_key: str, score: dict) -> None: ...
    def get_scores(self, cid: str) -> dict: ...
    def save_report(self, cid: str, round_key: str, report: str) -> None: ...
    def get_report(self, cid: str, round_key: str) -> str: ...
```

In `CandidateStore.__init__`, add the new backing dicts (after `self._stages = {}`):

```python
        self._records: dict[tuple[str, str], InterviewRecord] = {}
        self._scores: dict[str, dict] = {}
        self._reports: dict[tuple[str, str], str] = {}
```

Add these methods to `CandidateStore` (next to the existing `set_stage`):

```python
    def get_stage(self, cid: str) -> str:
        return self._stages.get(cid, "new_greeting")

    def save_interview_record(self, rec: InterviewRecord) -> None:
        self._records[(rec.candidate_id, rec.interview_id)] = rec

    def get_interview_record(self, cid: str, iid: str):
        return self._records.get((cid, iid))

    def save_score(self, cid: str, round_key: str, score: dict) -> None:
        self._scores.setdefault(cid, {})[round_key] = score

    def get_scores(self, cid: str) -> dict:
        return self._scores.get(cid, {})

    def save_report(self, cid: str, round_key: str, report: str) -> None:
        self._reports[(cid, round_key)] = report

    def get_report(self, cid: str, round_key: str) -> str:
        return self._reports.get((cid, round_key), "")
```

- [ ] **Step 3: Run the test to verify it passes**

Run: `python -m pytest tests/test_store_truth.py -v`
Expected: PASS (4 tests)

- [ ] **Step 4: Commit**

```bash
git add src/tools/datastore.py tests/test_store_truth.py
git commit -m "feat(store): add InterviewRecord + stage/score/report read-write as source of truth"
```

### Task 1.2: Persist stage transitions to the store

**Files:**
- Modify: `src/graph/nodes/scores/resume_score.py`
- Modify: `src/graph/nodes/workflows/interview_invite_workflow.py`
- Test: `tests/test_store_truth.py` (append)

- [ ] **Step 1: Write the failing test (append to `tests/test_store_truth.py`)**

```python
import pytest
from graph.state import AgentState


@pytest.mark.asyncio
async def test_resume_score_persists_stage_to_store(monkeypatch):
    from graph.nodes.scores import resume_score as mod
    from tools.datastore import get_store

    class _P:
        async def score_candidate(self, **kw):
            return {"score": 82, "reasons": [], "highlights": [], "concerns": []}
    monkeypatch.setattr(mod, "get_llm_provider", lambda: _P())

    get_store().set_stage("resume_01", "resume_screening")
    state: AgentState = {"candidate_id": "resume_01", "current_stage": "resume_screening",
                         "tool_results": {"get_candidate_resume": {"parsed": {"skills": ["Java"]}}},
                         "scores": {}}
    await mod.resume_score_node(state)
    assert get_store().get_stage("resume_01") == "tech_interview"
```

Run: `python -m pytest tests/test_store_truth.py::test_resume_score_persists_stage_to_store -v`
Expected: FAIL — store stage stays `resume_screening`

- [ ] **Step 2: Persist stage in `resume_score_node`**

In `src/graph/nodes/scores/resume_score.py`, add the store import and write-back where the stage advances:

```python
from tools.datastore import get_store   # add near other imports
```

Replace the pass block:

```python
    updates: AgentState = {"scores": scores}
    if result.get("score", 0) >= 60:
        updates["current_stage"] = "tech_interview"
        get_store().set_stage(state.get("candidate_id", ""), "tech_interview")
```

- [ ] **Step 3: Persist stage in `interview_invite_workflow_node`**

In `src/graph/nodes/workflows/interview_invite_workflow.py`, add `from tools.datastore import get_store` and after computing `new_stage`:

```python
    if new_stage:
        updates["current_stage"] = new_stage
        get_store().set_stage(cid, new_stage)
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `python -m pytest tests/test_store_truth.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/graph/nodes/scores/resume_score.py src/graph/nodes/workflows/interview_invite_workflow.py tests/test_store_truth.py
git commit -m "fix(store): persist stage transitions to store (not only AgentState)"
```

### Task 1.3: `entry` reads stage authoritatively from store

**Files:**
- Modify: `src/graph/nodes/entry.py`
- Test: `tests/test_store_truth.py` (append)

- [ ] **Step 1: Write the failing test**

```python
@pytest.mark.asyncio
async def test_entry_reads_stage_from_store():
    from graph.nodes.entry import entry_node
    from tools.datastore import get_store
    get_store().set_stage("resume_01", "tech_interview")
    # state carries a STALE stage; entry must prefer the store's value
    result = await entry_node({"candidate_id": "resume_01", "current_stage": "new_greeting"})
    assert result["current_stage"] == "tech_interview"
```

Run: `python -m pytest tests/test_store_truth.py::test_entry_reads_stage_from_store -v`
Expected: FAIL — entry keeps `new_greeting` (current code only sets stage when absent)

- [ ] **Step 2: Make `entry` authoritative on store stage**

In `src/graph/nodes/entry.py`, replace the auto-fetch block:

```python
    # Auto-fetch candidate info — store is the source of truth for stage
    try:
        info = await registry.execute("get_candidate_state", candidate_id=cid)
        updates["candidate_name"] = info.data.get("name", "")
        stage = info.data.get("stage", "new_greeting")
        updates["current_stage"] = stage            # always trust the store
    except Exception:
        updates["candidate_name"] = f"候选人{cid}"
        stage = state.get("current_stage", "new_greeting")
        updates["current_stage"] = stage
```

> Note: `get_candidate_state` already returns `store.get_stage(cid)` via `get_candidate()` — no tool change needed.

- [ ] **Step 3: Run the test to verify it passes**

Run: `python -m pytest tests/test_store_truth.py -v`
Expected: PASS

- [ ] **Step 4: Run the full fast suite (no regressions)**

Run: `python -m pytest -m "not slow and not requires_api_key" -q`
Expected: PASS (existing count + new store tests)

- [ ] **Step 5: Commit**

```bash
git add src/graph/nodes/entry.py tests/test_store_truth.py
git commit -m "fix(entry): read candidate stage authoritatively from store"
```

---

## Part 2: Pipeline Rules

### Task 2.1: `next_stage` pure function

**Files:**
- Create: `src/pipeline/__init__.py`
- Create: `src/pipeline/rules.py`
- Test: `tests/test_pipeline_rules.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_pipeline_rules.py
"""Pipeline stage-transition rules."""
import pytest
from pipeline.rules import next_stage


@pytest.mark.parametrize("stage,verdict,expected", [
    ("tech_interview", "pass", "hr_interview"),
    ("hr_interview", "pass", "offer_pending"),
    ("tech_interview", "fail", "eliminated"),
    ("hr_interview", "fail", "eliminated"),
])
def test_next_stage(stage, verdict, expected):
    assert next_stage(stage, verdict) == expected


def test_unknown_stage_unchanged_on_pass():
    assert next_stage("communicating", "pass") == "communicating"
```

Run: `python -m pytest tests/test_pipeline_rules.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'pipeline'`

- [ ] **Step 2: Implement the rule**

```python
# src/pipeline/__init__.py
"""Pipeline stage-transition rules (pure)."""
```

```python
# src/pipeline/rules.py
"""Pure stage-transition rules shared by both agents.

Terminal outcomes (offer_pending, eliminated) are decision gates — the SEND of
offer/rejection is a human action, never automated. This function only computes
the next pipeline stage.
"""

_PASS_TRANSITIONS = {
    "tech_interview": "hr_interview",
    "hr_interview": "offer_pending",
}


def next_stage(current_stage: str, verdict: str) -> str:
    if verdict == "fail":
        return "eliminated"
    return _PASS_TRANSITIONS.get(current_stage, current_stage)
```

- [ ] **Step 3: Run the test to verify it passes**

Run: `python -m pytest tests/test_pipeline_rules.py -v`
Expected: PASS (5 cases)

- [ ] **Step 4: Commit**

```bash
git add src/pipeline/ tests/test_pipeline_rules.py
git commit -m "feat(pipeline): add pure next_stage transition rule"
```

---

## Part 3: Split the Conversation Graph

### Task 3.1: Add interview-scoring state fields

**Files:**
- Modify: `src/graph/state.py`

- [ ] **Step 1: Add fields to `AgentState`**

In `src/graph/state.py`, add inside `AgentState` (under the LLM 评分结果 section):

```python
    # 面试评分图专用
    interview_record: dict
    verdict: str
    report: str
```

- [ ] **Step 2: Verify import still works**

Run: `python -c "import sys; sys.path.insert(0,'src'); from graph.state import AgentState; print('ok')"`
Expected: prints `ok`

- [ ] **Step 3: Commit**

```bash
git add src/graph/state.py
git commit -m "feat(state): add interview_record/verdict/report fields"
```

### Task 3.2: Remove interview nodes from the conversation graph

**Files:**
- Modify: `src/graph/graph.py`
- Modify: `src/graph/nodes/scene_router.py`
- Test: `tests/test_graph.py` (append)

- [ ] **Step 1: Write the failing test (append to `tests/test_graph.py`)**

```python
def test_conversation_graph_has_no_interview_nodes():
    from graph.graph import ALL_NODES
    for n in ("interview_sim_workflow", "interview_feedback_workflow", "interview_score"):
        assert n not in ALL_NODES
    assert "resume_score" in ALL_NODES and "response" in ALL_NODES
```

Run: `python -m pytest tests/test_graph.py::test_conversation_graph_has_no_interview_nodes -v`
Expected: FAIL — interview nodes still present

- [ ] **Step 2: Strip interview nodes/edges in `src/graph/graph.py`**

Remove the imports of `interview_feedback_workflow_node`, `interview_sim_workflow_node`, `interview_score_node`. Delete these lines from `build_graph`:

```python
    builder.add_node("interview_feedback_workflow", interview_feedback_workflow_node)
    builder.add_node("interview_sim_workflow", interview_sim_workflow_node)
    builder.add_node("interview_score", interview_score_node)
```

Update the conditional edges to drop interview workflow targets (keep only message/resume_screen/interview_invite):

```python
    builder.add_conditional_edges("scene_router", route_scene_to_workflow, {
        "message_workflow": "message_workflow",
        "resume_screen_workflow": "resume_screen_workflow",
        "interview_invite_workflow": "interview_invite_workflow",
    })
```

Delete the interview edges and keep:

```python
    builder.add_edge("message_workflow", "response")
    builder.add_edge("resume_screen_workflow", "resume_score")
    builder.add_edge("resume_score", "response")
    builder.add_edge("interview_invite_workflow", "response")
    builder.add_edge("response", "end")
```

Update `ALL_NODES`:

```python
ALL_NODES = ["entry", "scene_router", "message_workflow", "resume_screen_workflow",
             "interview_invite_workflow", "resume_score", "response"]
```

Remove the now-dead `interview_*` keys from `_extract_key_fields`'s `extractors` dict.

- [ ] **Step 3: Remove tech/hr forced-sim routing in `scene_router.py`**

Delete the early-return block (the `if stage in ("tech_interview", "hr_interview")` that returns `interview_sim`). Also fix `SCENE_TO_WORKFLOW` so `interview_feedback` no longer targets a removed node:

```python
    "interview_feedback": "message_workflow",
```

- [ ] **Step 4: Run tests to verify**

Run: `python -m pytest tests/test_graph.py tests/test_nodes.py -v`
Expected: PASS

- [ ] **Step 5: Run the full fast suite**

Run: `python -m pytest -m "not slow and not requires_api_key" -q`
Expected: PASS (the two e2e interview-path expectations were already lenient; conversation flows unaffected)

- [ ] **Step 6: Commit**

```bash
git add src/graph/graph.py src/graph/nodes/scene_router.py tests/test_graph.py
git commit -m "refactor(graph): drop interview nodes from conversation graph; remove forced sim routing"
```

---

## Part 4: Interview Scoring Graph

### Task 4.1: `ingest_record` node (validation)

**Files:**
- Create: `src/graph/nodes/interview/__init__.py`
- Create: `src/graph/nodes/interview/ingest_record.py`
- Test: `tests/test_interview_graph.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_interview_graph.py
"""Interview scoring graph: ingest, score, report."""
import pytest
from graph.nodes.interview.ingest_record import ingest_record_node


@pytest.mark.asyncio
async def test_ingest_rejects_empty_record():
    state = {"interview_record": {"candidate_id": "c", "interview_id": "i",
                                  "interview_type": "tech", "transcript": [], "feedback": {}}}
    result = await ingest_record_node(state)
    assert result.get("error")


@pytest.mark.asyncio
async def test_ingest_accepts_record_with_transcript():
    state = {"interview_record": {"candidate_id": "c", "interview_id": "i",
                                  "interview_type": "tech",
                                  "transcript": [{"role": "user", "content": "ans"}], "feedback": {}}}
    result = await ingest_record_node(state)
    assert not result.get("error")
    assert result["current_stage"] == "tech_interview"
```

Run: `python -m pytest tests/test_interview_graph.py -v`
Expected: FAIL — module missing

- [ ] **Step 2: Implement the node**

```python
# src/graph/nodes/interview/__init__.py
"""Interview scoring graph nodes."""
```

```python
# src/graph/nodes/interview/ingest_record.py
"""Ingest + validate an InterviewRecord into state."""
from graph.state import AgentState
from config.logging_setup import get_logger

logger = get_logger("graph.interview.ingest")


async def ingest_record_node(state: AgentState) -> AgentState:
    rec = state.get("interview_record", {}) or {}
    has_content = bool(rec.get("transcript") or rec.get("feedback"))
    if not has_content:
        logger.warning("ingest: empty record (no transcript/feedback)")
        return {"error": "interview_record_empty"}
    itype = rec.get("interview_type", "tech")
    stage = "hr_interview" if itype == "hr" else "tech_interview"
    logger.info(f"ingest record type={itype}", extra={"event": "interview_ingest",
                "candidate_id": rec.get("candidate_id", "")})
    return {"current_stage": stage, "error": None}
```

- [ ] **Step 3: Run the test to verify it passes**

Run: `python -m pytest tests/test_interview_graph.py -v`
Expected: PASS (2 tests)

- [ ] **Step 4: Commit**

```bash
git add src/graph/nodes/interview/__init__.py src/graph/nodes/interview/ingest_record.py tests/test_interview_graph.py
git commit -m "feat(interview): add ingest_record node with content validation"
```

### Task 4.2: `score` node (reuse provider.score_candidate)

**Files:**
- Create: `src/graph/nodes/interview/score.py`
- Test: `tests/test_interview_graph.py` (append)

- [ ] **Step 1: Write the failing test**

```python
@pytest.mark.asyncio
async def test_score_node_produces_verdict(monkeypatch):
    from graph.nodes.interview import score as mod

    class _P:
        async def score_candidate(self, **kw):
            return {"score": 75, "reasons": ["r"], "highlights": ["h"], "concerns": []}
    monkeypatch.setattr(mod, "get_llm_provider", lambda: _P())

    state = {"current_stage": "tech_interview",
             "interview_record": {"candidate_id": "c", "interview_id": "i", "interview_type": "tech",
                                  "transcript": [{"role": "user", "content": "ans"}], "feedback": {}},
             "scores": {}}
    result = await mod.interview_score_node(state)
    assert result["verdict"] == "pass"          # 75 >= 60
    assert result["scores"]["tech_interview"]["score"] == 75


@pytest.mark.asyncio
async def test_score_node_fail_below_threshold(monkeypatch):
    from graph.nodes.interview import score as mod
    class _P:
        async def score_candidate(self, **kw):
            return {"score": 40, "reasons": [], "highlights": [], "concerns": ["weak"]}
    monkeypatch.setattr(mod, "get_llm_provider", lambda: _P())
    state = {"current_stage": "hr_interview",
             "interview_record": {"candidate_id": "c", "interview_id": "i", "interview_type": "hr",
                                  "transcript": [], "feedback": {"overall": "meh"}}, "scores": {}}
    result = await mod.interview_score_node(state)
    assert result["verdict"] == "fail"
```

Run: `python -m pytest tests/test_interview_graph.py -k score -v`
Expected: FAIL — module missing

- [ ] **Step 2: Implement the node**

```python
# src/graph/nodes/interview/score.py
"""Score an interview record — MVP reuses provider.score_candidate."""
from graph.state import AgentState
from graph.provider import get_llm_provider
from config.logging_setup import get_logger

logger = get_logger("graph.interview.score")
PASS_THRESHOLD = 60


async def interview_score_node(state: AgentState) -> AgentState:
    provider = get_llm_provider()
    rec = state.get("interview_record", {}) or {}
    stage = state.get("current_stage", "tech_interview")

    if rec.get("transcript"):
        conversation = [{"role": m["role"], "content": m["content"]} for m in rec["transcript"]]
    else:
        conversation = [{"role": "system", "content": f"面试反馈: {rec.get('feedback', {})}"}]

    result = await provider.score_candidate(resume={}, jd={}, stage=stage, conversation=conversation)
    score_val = result.get("score", 0)
    verdict = "pass" if score_val >= PASS_THRESHOLD else "fail"

    scores = dict(state.get("scores", {}))
    scores[stage] = {**result, "verdict": verdict}

    logger.info(f"interview_scored stage={stage} score={score_val} verdict={verdict}",
                extra={"event": "interview_scored", "stage": stage, "score": score_val})
    return {"scores": scores, "verdict": verdict}
```

- [ ] **Step 3: Run the test to verify it passes**

Run: `python -m pytest tests/test_interview_graph.py -k score -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add src/graph/nodes/interview/score.py tests/test_interview_graph.py
git commit -m "feat(interview): add score node (reuse provider.score_candidate, threshold verdict)"
```

### Task 4.3: `report` node (apply next_stage, write back to store)

**Files:**
- Create: `src/graph/nodes/interview/report.py`
- Test: `tests/test_interview_graph.py` (append)

- [ ] **Step 1: Write the failing test**

```python
@pytest.mark.asyncio
async def test_report_writes_back_and_advances(monkeypatch):
    from graph.nodes.interview import report as mod
    from tools.datastore import get_store
    get_store().set_stage("resume_02", "tech_interview")
    state = {"candidate_id": "resume_02", "current_stage": "tech_interview", "verdict": "pass",
             "scores": {"tech_interview": {"score": 78, "verdict": "pass",
                                           "highlights": ["稳"], "concerns": []}}}
    result = await mod.report_node(state)
    assert result["report"]
    assert get_store().get_stage("resume_02") == "hr_interview"          # next_stage applied
    assert get_store().get_scores("resume_02")["tech_interview"]["score"] == 78
    assert get_store().get_report("resume_02", "tech_interview")
```

Run: `python -m pytest tests/test_interview_graph.py -k report -v`
Expected: FAIL — module missing

- [ ] **Step 2: Implement the node**

```python
# src/graph/nodes/interview/report.py
"""Build HR-facing report, apply pipeline rule, write back to store (pull-mode)."""
from graph.state import AgentState
from tools.datastore import get_store
from pipeline.rules import next_stage
from config.logging_setup import get_logger

logger = get_logger("graph.interview.report")


async def report_node(state: AgentState) -> AgentState:
    cid = state.get("candidate_id", "")
    stage = state.get("current_stage", "tech_interview")
    verdict = state.get("verdict", "fail")
    sd = state.get("scores", {}).get(stage, {})

    report = (
        f"【{stage} 评分报告】\n"
        f"得分: {sd.get('score', 'N/A')} | 结论: {verdict}\n"
        f"亮点: {'、'.join(sd.get('highlights', [])) or '—'}\n"
        f"风险: {'、'.join(sd.get('concerns', [])) or '—'}\n"
        f"建议: {'进入下一环节' if verdict == 'pass' else '建议淘汰（拒信需人工发送）'}"
    )

    store = get_store()
    store.save_score(cid, stage, sd)
    store.save_report(cid, stage, report)
    advanced = next_stage(stage, verdict)
    store.set_stage(cid, advanced)          # pull-mode: only write store, never message candidate

    logger.info(f"report stage={stage}->{advanced} verdict={verdict}",
                extra={"event": "interview_report", "candidate_id": cid, "next_stage": advanced})
    return {"report": report, "current_stage": advanced}
```

- [ ] **Step 3: Run the test to verify it passes**

Run: `python -m pytest tests/test_interview_graph.py -k report -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add src/graph/nodes/interview/report.py tests/test_interview_graph.py
git commit -m "feat(interview): add report node — next_stage + store write-back (pull-mode)"
```

### Task 4.4: Compile the interview graph + streaming

**Files:**
- Create: `src/graph/interview_graph.py`
- Test: `tests/test_interview_graph.py` (append)

- [ ] **Step 1: Write the failing test**

```python
@pytest.mark.asyncio
async def test_interview_graph_end_to_end(monkeypatch):
    import graph.nodes.interview.score as smod
    class _P:
        async def score_candidate(self, **kw):
            return {"score": 82, "reasons": [], "highlights": ["强"], "concerns": []}
    monkeypatch.setattr(smod, "get_llm_provider", lambda: _P())

    from graph.interview_graph import interview_app, INTERVIEW_NODES
    from tools.datastore import get_store
    get_store().set_stage("resume_03", "tech_interview")
    init = {"candidate_id": "resume_03",
            "interview_record": {"candidate_id": "resume_03", "interview_id": "int_t",
                                 "interview_type": "tech",
                                 "transcript": [{"role": "user", "content": "我用过 Spring"}],
                                 "feedback": {}}, "scores": {}}
    result = await interview_app.ainvoke(init, {"configurable": {"thread_id": "iv_resume_03"}})
    assert result["verdict"] == "pass"
    assert result["report"]
    assert get_store().get_stage("resume_03") == "hr_interview"
    assert INTERVIEW_NODES == ["ingest_record", "interview_score", "report"]
```

Run: `python -m pytest tests/test_interview_graph.py -k end_to_end -v`
Expected: FAIL — module missing

- [ ] **Step 2: Implement the graph**

```python
# src/graph/interview_graph.py
"""Interview scoring graph — pure scorer, independent of the conversation graph."""
import time
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from graph.state import AgentState
from graph.nodes.interview.ingest_record import ingest_record_node
from graph.nodes.interview.score import interview_score_node
from graph.nodes.interview.report import report_node
from graph.graph import _make_serializable

INTERVIEW_NODES = ["ingest_record", "interview_score", "report"]


def build_interview_graph() -> StateGraph:
    b = StateGraph(AgentState)
    b.add_node("ingest_record", ingest_record_node)
    b.add_node("interview_score", interview_score_node)
    b.add_node("report", report_node)
    b.set_entry_point("ingest_record")
    b.add_edge("ingest_record", "interview_score")
    b.add_edge("interview_score", "report")
    b.add_edge("report", END)
    return b


def compile_interview_graph():
    return build_interview_graph().compile(checkpointer=MemorySaver())


interview_app = compile_interview_graph()


async def stream_interview_graph(initial_state: AgentState, config: dict):
    start = time.time()
    yield {"type": "run_start", "nodes": INTERVIEW_NODES, "timestamp": start}
    accumulated = dict(initial_state)
    step = 0
    async for chunk in interview_app.astream(initial_state, config):
        for node_name, update in chunk.items():
            accumulated = {**accumulated, **update}
            yield {"type": "node_done", "node": node_name, "step": step,
                   "state": _make_serializable(accumulated),
                   "duration_ms": 0, "timestamp": time.time()}
            step += 1
    yield {"type": "run_done", "total_steps": step,
           "duration_ms": round((time.time() - start) * 1000), "timestamp": time.time()}
```

- [ ] **Step 3: Run the test to verify it passes**

Run: `python -m pytest tests/test_interview_graph.py -v`
Expected: PASS (all interview-graph tests)

- [ ] **Step 4: Commit**

```bash
git add src/graph/interview_graph.py tests/test_interview_graph.py
git commit -m "feat(interview): compile interview scoring graph + streaming"
```

---

## Part 5: Dev Interview Source + REST Doors

### Task 5.1: Dev interview source (relocate sim)

**Files:**
- Create: `src/tools/interview_source.py`
- Test: `tests/test_interview_graph.py` (append)

- [ ] **Step 1: Write the failing test**

```python
@pytest.mark.asyncio
async def test_mock_interview_source_produces_record(monkeypatch):
    monkeypatch.setenv("SKIP_INTERVIEW_SIM", "true")   # force canned path (no live API)
    from tools.interview_source import generate_mock_interview
    from tools.datastore import get_store
    rec = await generate_mock_interview("resume_01", "tech")
    assert rec.has_content()                      # canned transcript present
    assert rec.interview_type == "tech"
    stored = get_store().get_interview_record("resume_01", rec.interview_id)
    assert stored is not None
```

Run: `python -m pytest tests/test_interview_graph.py -k mock_interview_source -v`
Expected: FAIL — module missing

- [ ] **Step 2: Implement the source**

```python
# src/tools/interview_source.py
"""Dev-only interview source: produce an InterviewRecord and save it to the store.

Production replaces this with a real interviewer's submitted feedback — the
InterviewRecord contract is identical, so downstream scoring is unchanged.
"""
import os
import uuid
from tools.datastore import get_store, InterviewRecord

_CANNED = {
    "tech": [
        {"role": "assistant", "content": "请介绍一个你做过的有挑战的技术项目。"},
        {"role": "user", "content": "我主导过订单系统的高并发改造，用 Redis 削峰 + 分库分表。"},
        {"role": "assistant", "content": "分库分表的路由键怎么选的？"},
        {"role": "user", "content": "按用户 ID 哈希，热点用户单独加缓存层。"},
    ],
    "hr": [
        {"role": "assistant", "content": "你期望的团队氛围是怎样的？"},
        {"role": "user", "content": "扁平、能快速试错，重视代码评审与知识共享。"},
    ],
}


async def generate_mock_interview(candidate_id: str, interview_type: str = "tech") -> InterviewRecord:
    iid = f"int_{uuid.uuid4().hex[:6]}"
    transcript = list(_CANNED.get(interview_type, _CANNED["tech"]))

    # When real keys exist and sim isn't skipped, a live DeepSeek<->Qwen sim could fill
    # the transcript here. MVP keeps the canned path deterministic for dev/tests.
    if os.getenv("SKIP_INTERVIEW_SIM") != "true" and os.getenv("DEEPSEEK_API_KEY") and os.getenv("QWEN_API_KEY"):
        pass  # live sim hook (out of MVP scope) — canned transcript used as-is

    rec = InterviewRecord(candidate_id=candidate_id, interview_id=iid,
                          interview_type=interview_type, transcript=transcript)
    get_store().save_interview_record(rec)
    return rec
```

- [ ] **Step 3: Run the test to verify it passes**

Run: `python -m pytest tests/test_interview_graph.py -k mock_interview_source -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add src/tools/interview_source.py tests/test_interview_graph.py
git commit -m "feat(interview): dev interview source produces+saves InterviewRecord"
```

### Task 5.2: REST endpoints — mock-interview, score, store reads

**Files:**
- Modify: `src/web/server.py`
- Test: `tests/test_rest_api.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_rest_api.py
"""REST doors for the interview scoring agent + store reads."""
import os
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _mock_env(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("SKIP_INTERVIEW_SIM", "true")
    from graph.provider import reset_provider
    reset_provider()


def _client():
    from web.server import app
    return TestClient(app)


def test_mock_interview_then_score_advances_stage():
    c = _client()
    from tools.datastore import get_store
    get_store().set_stage("resume_01", "tech_interview")

    r1 = c.post("/api/candidates/resume_01/mock-interview", json={"interview_type": "tech"})
    assert r1.status_code == 200
    iid = r1.json()["interview_id"]
    assert r1.json()["record"]["transcript"]

    r2 = c.post(f"/api/interviews/{iid}/score", json={"candidate_id": "resume_01"})
    assert r2.status_code == 200
    body = r2.json()
    assert body["verdict"] in ("pass", "fail")
    assert body["report"]

    r3 = c.get("/api/candidates/resume_01/pipeline")
    assert r3.status_code == 200
    assert r3.json()["stage"] in ("hr_interview", "eliminated")   # advanced by report node
```

Run: `python -m pytest tests/test_rest_api.py -v`
Expected: FAIL — endpoints 404

- [ ] **Step 2: Add the endpoints in `src/web/server.py`**

Add imports near the top:

```python
from graph.interview_graph import stream_interview_graph
from tools.interview_source import generate_mock_interview
```

Add these routes (after the existing `/api/jds/{jd_id}` route):

```python
@app.post("/api/candidates/{cid}/mock-interview")
async def mock_interview(cid: str, body: dict | None = None):
    itype = (body or {}).get("interview_type", "tech")
    rec = await generate_mock_interview(cid, itype)
    return {"interview_id": rec.interview_id, "record": rec.to_dict()}


@app.post("/api/interviews/{interview_id}/score")
async def score_interview(interview_id: str, body: dict | None = None):
    cid = (body or {}).get("candidate_id", "")
    store = get_store()
    rec = store.get_interview_record(cid, interview_id)
    if rec is None:
        return {"error": "record_not_found"}
    init = {"candidate_id": cid, "interview_record": rec.to_dict(), "scores": {}}
    config = {"configurable": {"thread_id": f"score_{cid}_{interview_id}"}}
    events = []
    async for ev in stream_interview_graph(init, config):
        events.append(ev)
    final = events[-2]["state"] if len(events) >= 2 else {}
    return {"verdict": final.get("verdict"), "report": final.get("report"),
            "scores": final.get("scores", {}), "events": events}


@app.get("/api/candidates/{cid}/pipeline")
async def candidate_pipeline(cid: str):
    store = get_store()
    return {"candidate_id": cid, "stage": store.get_stage(cid),
            "scores": store.get_scores(cid)}
```

- [ ] **Step 3: Run the test to verify it passes**

Run: `python -m pytest tests/test_rest_api.py -v`
Expected: PASS

- [ ] **Step 4: Run the full fast suite**

Run: `python -m pytest -m "not slow and not requires_api_key" -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/web/server.py tests/test_rest_api.py
git commit -m "feat(web): add mock-interview, score, and pipeline REST endpoints"
```

---

## Part 6: Web Console (manual verification — front-end)

### Task 6.1: Dynamic Trace from `run_start.nodes`

**Files:**
- Modify: `src/web/static/index.html`

- [ ] **Step 1: Build the node bar dynamically**

In the `<script>`, change the `run_start` handler to (re)build the node bar from the event, and make `buildNodeBar`/`markDone` accept a node list. Replace the hardcoded reliance on `NODES`:

```javascript
let RUN_NODES = NODES.slice();   // current run's node list (defaults to conversation graph)
function buildNodeBar(){
  let h="";RUN_NODES.forEach((n,i)=>{h+=`<div class="node-p n-null" id="p-${n}">${NL[n]||n}</div>`;if(i<RUN_NODES.length-1)h+=`<span class="node-a" id="a-${i}">→</span>`});
  document.getElementById("nb").innerHTML=h;
}
```

In `handle(ev)`, replace `case"run_start":break;` with:

```javascript
    case"run_start": if(Array.isArray(ev.nodes)&&ev.nodes.length){RUN_NODES=ev.nodes;buildNodeBar();resetNodeBar();} break;
```

Add label entries for the interview-graph nodes to `NL`:

```javascript
const NL={entry:"Entry",scene_router:"SceneRouter",message_workflow:"消息",resume_screen_workflow:"简历筛选",interview_invite_workflow:"面试邀约",resume_score:"简历评分",response:"回复",ingest_record:"载入记录",interview_score:"面试评分",report:"评分报告"};
```

- [ ] **Step 2: Manual verification**

Run: `cd src && WEB_RELOAD=true python -m web.server` (then open http://localhost:8080)
- Send a candidate message → Trace shows conversation nodes.
- (After Task 6.2) Trigger a score → Trace re-renders with `载入记录 → 面试评分 → 评分报告`.
Expected: node bar reflects whichever graph is running.

- [ ] **Step 3: Commit**

```bash
git add src/web/static/index.html
git commit -m "feat(web): dynamic Trace node bar from run_start.nodes"
```

### Task 6.2: Interview ops + score card + stage badges + HR review

**Files:**
- Modify: `src/web/static/index.html`

- [ ] **Step 1: Add an "面试/评分" ops block to the Test Bank panel**

Inside the `#tbBody` panel (after the JD `<details>`), add:

```html
<details class="tb-c" open>
  <summary>🎤 面试 / 评分</summary>
  <div style="display:flex;gap:4px;margin:4px 0">
    <select id="ivType" style="flex:1;background:var(--bg);border:1px solid var(--bd);color:var(--tx);font-size:.65rem;border-radius:4px"><option value="tech">技术面</option><option value="hr">HR面</option></select>
    <button onclick="genInterview()" style="font-size:.6rem;background:var(--yl);border:none;border-radius:4px;cursor:pointer">生成面试</button>
    <button onclick="scoreInterview()" id="scoreBtn" disabled style="font-size:.6rem;background:var(--or);border:none;border-radius:4px;cursor:pointer">评分</button>
  </div>
  <div id="ivRecord" style="font-size:.6rem;color:var(--mu)"></div>
  <div id="scoreCard"></div>
</details>
```

- [ ] **Step 2: Add the JS handlers**

```javascript
let lastIid=null;
async function genInterview(){
  let t=document.getElementById("ivType").value;
  let r=await fetch(`/api/candidates/${selCid}/mock-interview`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({interview_type:t})});
  let d=await r.json();lastIid=d.interview_id;
  document.getElementById("ivRecord").innerHTML=`📄 ${d.interview_id} · ${d.record.transcript.length} 轮<br>`+d.record.transcript.map(m=>`<b>${m.role==='assistant'?'面试官':'候选人'}:</b> ${esc(m.content)}`).join("<br>");
  document.getElementById("scoreBtn").disabled=false;
}
async function scoreInterview(){
  if(!lastIid)return;
  document.getElementById("el").innerHTML="";RUN_NODES=["ingest_record","interview_score","report"];buildNodeBar();resetNodeBar();
  let r=await fetch(`/api/interviews/${lastIid}/score`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({candidate_id:selCid})});
  let d=await r.json();
  (d.events||[]).forEach(ev=>{if(ev.type==="node_done"){let i=RUN_NODES.indexOf(ev.node);if(i>=0)markDone(ev.node,i);addEvent(ev);}});
  let pass=d.verdict==="pass";
  document.getElementById("scoreCard").innerHTML=`<div class="ec" style="border-color:${pass?'var(--gn)':'var(--rd)'}"><b>${pass?'✅ 通过':'❌ 未通过'}</b><pre style="white-space:pre-wrap;font-size:.62rem">${esc(d.report||'')}</pre></div>`;
  loadTestBank();   // refresh stage badges
}
```

- [ ] **Step 3: Add stage/score badges to the candidate list**

In `loadTestBank`, fetch pipeline state per candidate and append a badge. After building each candidate's `tb-item`, add a pipeline fetch:

```javascript
fetch('/api/candidates/'+c.id+'/pipeline').then(r=>r.json()).then(p=>{let el=document.getElementById('stg-'+c.id);if(el){let sc=Object.entries(p.scores||{}).map(([k,v])=>`${k.split('_')[0]}:${v.score||'?'}`).join(' ');el.textContent=`[${p.stage}] ${sc}`;}});
```

And add `<span id="stg-${c.id}" ...>` into each candidate `tb-item` template (next to the resume indicator). For `offer_pending`/`eliminated`, render the HR-review note:

```javascript
if(p.stage==='offer_pending'||p.stage==='eliminated'){el.innerHTML+=` <b style="color:var(--yl)">⟶ 需HR决策(${p.stage==='offer_pending'?'发offer':'发拒信'})</b>`;}
```

- [ ] **Step 4: Manual verification (full flow)**

Run: `cd src && WEB_RELOAD=true python -m web.server`
1. Pick `resume_01`, send a message → conversation Trace runs.
2. In 面试/评分: select 技术面 → 生成面试 (record shows) → 评分 (Trace shows interview nodes, score card renders).
3. Candidate list badge updates to `[hr_interview]` or `[eliminated]`.
4. Drive to `offer_pending` → list shows "⟶ 需HR决策(发offer)"; confirm **no offer/rejection is auto-sent** in Chat.
Expected: full pipeline visible; offer/rejection remain human actions.

- [ ] **Step 5: Commit**

```bash
git add src/web/static/index.html
git commit -m "feat(web): interview ops, score card, stage badges, HR-review note"
```

---

## Part 7: Integration & Full-Flow Verification

### Task 7.1: End-to-end pipeline test

**Files:**
- Test: `tests/test_e2e_split.py`

- [ ] **Step 1: Write the test**

```python
# tests/test_e2e_split.py
"""Full split-agent loop: schedule -> record -> score -> stage advance (store)."""
import os
import pytest


@pytest.fixture(autouse=True)
def _mock(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("SKIP_INTERVIEW_SIM", "true")
    from graph.provider import reset_provider
    reset_provider()


@pytest.mark.asyncio
async def test_full_loop_tech_then_hr():
    from tools.datastore import get_store
    from tools.interview_source import generate_mock_interview
    from graph.interview_graph import interview_app

    store = get_store()
    store.set_stage("resume_05", "tech_interview")

    # Tech round
    rec = await generate_mock_interview("resume_05", "tech")
    await interview_app.ainvoke(
        {"candidate_id": "resume_05", "interview_record": rec.to_dict(), "scores": {}},
        {"configurable": {"thread_id": "e2e_t"}})
    # mock score_candidate returns 82 -> pass -> hr_interview
    assert store.get_stage("resume_05") == "hr_interview"

    # HR round
    rec2 = await generate_mock_interview("resume_05", "hr")
    await interview_app.ainvoke(
        {"candidate_id": "resume_05", "interview_record": rec2.to_dict(), "scores": {}},
        {"configurable": {"thread_id": "e2e_h"}})
    assert store.get_stage("resume_05") == "offer_pending"
    assert store.get_report("resume_05", "hr_interview")
```

Run: `python -m pytest tests/test_e2e_split.py -v`
Expected: PASS

- [ ] **Step 2: Run the entire fast suite**

Run: `python -m pytest -m "not slow and not requires_api_key" -q`
Expected: PASS (all prior + new)

- [ ] **Step 3: Update `CLAUDE.md` architecture section**

Edit the "## 架构" section of `CLAUDE.md` to describe two graphs (`conversation_graph` in `graph/graph.py`, `interview_graph` in `graph/interview_graph.py`), the store-as-truth rule, and the new REST doors. (Keep it ≤ the existing section length.)

- [ ] **Step 4: Commit**

```bash
git add tests/test_e2e_split.py CLAUDE.md
git commit -m "test: full split-agent loop e2e; docs: update CLAUDE.md architecture"
```

- [ ] **Step 5: Archive the OpenSpec change**

Run: `openspec archive split-conversation-and-scoring-agents` (or the `/opsx:archive` skill) once all tasks are checked and the suite is green.

---

## Self-Review

**1. Spec coverage** (against the 5 capability specs):
- `candidate-store` → Part 1 (InterviewRecord, stage truth, scores/report, Store protocol). ✓
- `pipeline-rules` → Part 2 (`next_stage`) + Part 4.3 (human-gate: report only writes store, never messages; offer/reject deferred to HR). ✓
- `scene-workflows` → Part 3 (drop interview nodes, remove forced routing). HR-facing terminal output is surfaced via Part 6.2 badges/notes (MVP: review note in console; richer entry-driven HR output is a follow-up). ⚠ partial — acceptable for MVP "flow works"; full entry-side HR recommendation can be a later task.
- `interview-scoring-agent` → Part 4 (ingest/score/report, record contract, threshold verdict, pull-mode write-back, independent REST entry in Part 5.2). ✓
- `web-test-console` → Part 6 (dynamic Trace, interview ops, score card, badges, HR-review note). ✓

**2. Placeholder scan:** No TBD/TODO; every code step has complete code; commands have expected output. ✓

**3. Type consistency:** `InterviewRecord` fields (`candidate_id`, `interview_id`, `interview_type`, `transcript`, `feedback`, `ratings`, `.has_content()`, `.to_dict()`) used identically across store, ingest, source, REST. `next_stage(stage, verdict)` signature consistent in rules + report. State keys (`interview_record`, `verdict`, `report`, `scores`, `current_stage`) consistent across nodes. `INTERVIEW_NODES` list matches the three node names and the front-end `RUN_NODES`/`NL`. ✓

**Known MVP gap (logged, not silently dropped):** the conversation agent's *entry-driven* HR recommendation at terminal stages (scene-workflows spec, Req "终局阶段产出面向 HR 的建议") is realized in MVP only as a console review note (Part 6.2), not as a graph-produced HR message. Promote to a dedicated entry/response branch in a follow-up if richer HR-facing output is needed.
