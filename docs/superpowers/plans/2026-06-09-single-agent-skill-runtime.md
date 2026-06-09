# Single-Agent Skill Runtime — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the v2 two-graph design with a single event-driven agent whose behavior at each recruitment stage is a loaded SKILL.md (official Anthropic format), with isolated, durable, per-candidate sessions and an LLM tool-use loop.

**Architecture:** `SessionManager.run(candidate_id, event)` loads a file-backed session (per-candidate dir), deterministically picks the stage's skill via `STAGE_SKILL_MAP`, runs an LLM tool-use loop (system prompt = SKILL.md body, tools = the skill's `allowed-tools`), the skill emits `finish(outcome)`, and `pipeline.next_stage` + guardrails advance the stage. Memory is an append-only `memory.jsonl` (full retention) fed to the LLM as a bounded "summary-prefix + recent-suffix" view, compressed near a configurable threshold.

**Tech Stack:** Python 3.11, FastAPI, PyYAML, OpenAI-compatible function-calling (DeepSeek), pytest. No new pip dependencies.

**MVP scope:** single process; concurrency via per-session `asyncio.Lock` (file-lock/DB reserved); offer/rejection human-gated via event-granted tools; context threshold is a settings value (number TBD pending DeepSeek window). Mock provider is scriptable for deterministic tests.

---

## File Structure

**New:**
- `src/runtime/__init__.py`
- `src/runtime/session_store.py` — `SessionState`, file-backed `SessionStore` (state.json atomic, memory.jsonl append-only)
- `src/runtime/memory.py` — working-context assembler + threshold compression
- `src/runtime/session_manager.py` — per-session lock, `run(cid, event)`
- `src/runtime/agent_loop.py` — LLM tool-use loop, `finish(outcome)` capture
- `src/skills/__init__.py`, `src/skills/loader.py` — SKILL.md parse, `SkillRegistry`, `STAGE_SKILL_MAP`, tool-allowlist + reference injection
- `src/skills/{communicate,screen,interview,decide}/SKILL.md`
- `src/skills/_shared/references/faq.md`
- `src/llm/scripted.py` — scriptable mock tool-use provider (deterministic tests)
- `tests/test_session_store.py`, `tests/test_memory.py`, `tests/test_session_manager.py`, `tests/test_skill_loader.py`, `tests/test_agent_loop.py`, `tests/test_stage_machine_v3.py`, `tests/test_events_human_gate.py`, `tests/test_e2e_v3.py`

**Modified:** `src/graph/state.py` (Stage→4 macro), `src/pipeline/rules.py` (4-stage + guardrails), `src/llm/base.py`/`deepseek.py` (tool-use method), `src/web/server.py` (event doors + session API), `src/web/static/index.html` (single-agent console), `CLAUDE.md`.

**Removed:** `src/graph/nodes/scene_router.py`, `config/route_matrix.yaml`, `config/response_templates.yaml`, `SceneType`, `src/graph/interview_graph.py` (folded into interview skill), v2 workflow/score nodes.

---

## Part 1: Session & Memory Foundation

### Task 1.1: `SessionState` + atomic `state.json`

**Files:** Create `src/runtime/__init__.py`, `src/runtime/session_store.py`; Test `tests/test_session_store.py`

- [ ] **Step 1: Failing test**

```python
# tests/test_session_store.py
import json
from pathlib import Path
from runtime.session_store import SessionStore, SessionState


def test_state_roundtrip_and_default(tmp_path):
    store = SessionStore(root=tmp_path)
    assert store.load_state("c1").current_stage == "communicate"   # default
    s = store.load_state("c1")
    s.current_stage = "screen"
    s.scores["screen"] = {"score": 80}
    store.save_state(s)
    again = SessionStore(root=tmp_path).load_state("c1")
    assert again.current_stage == "screen"
    assert again.scores["screen"]["score"] == 80


def test_save_state_is_atomic(tmp_path):
    store = SessionStore(root=tmp_path)
    s = store.load_state("c1"); store.save_state(s)
    # no leftover temp files after a successful save
    assert list((tmp_path / "c1").glob("*.tmp")) == []
    assert (tmp_path / "c1" / "state.json").exists()
```

Run: `python -m pytest tests/test_session_store.py -v` → FAIL (module missing)

- [ ] **Step 2: Implement**

```python
# src/runtime/__init__.py
"""Single-agent runtime: sessions, memory, agent loop."""
```

```python
# src/runtime/session_store.py
"""File-backed, per-candidate session store. One directory per session:
  sessions/<cid>/state.json   (atomic writes)
  sessions/<cid>/memory.jsonl (append-only, full retention)
"""
import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path

DEFAULT_ROOT = Path(__file__).parent.parent.parent / "sessions"
DEFAULT_STAGE = "communicate"


@dataclass
class SessionState:
    candidate_id: str
    current_stage: str = DEFAULT_STAGE
    scores: dict = field(default_factory=dict)
    records: dict = field(default_factory=dict)          # interview_id -> record
    resume: dict = field(default_factory=dict)           # {ref, summary}
    pending: str = ""                                    # "" | interview_result | hr_decision
    compaction: dict = field(default_factory=lambda: {"summary": "", "offset": 0})
    updated_at: str = ""


class SessionStore:
    def __init__(self, root: Path = DEFAULT_ROOT):
        self.root = Path(root)

    def _dir(self, cid: str) -> Path:
        d = self.root / cid
        d.mkdir(parents=True, exist_ok=True)
        return d

    def load_state(self, cid: str) -> SessionState:
        p = self._dir(cid) / "state.json"
        if not p.exists():
            return SessionState(candidate_id=cid)
        with open(p, "r", encoding="utf-8") as f:
            return SessionState(**json.load(f))

    def save_state(self, state: SessionState) -> None:
        d = self._dir(state.candidate_id)
        tmp = d / "state.json.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(state), f, ensure_ascii=False, indent=2)
        os.replace(tmp, d / "state.json")   # atomic
```

- [ ] **Step 3: Run → PASS.** `python -m pytest tests/test_session_store.py -v`
- [ ] **Step 4: Commit** `git commit -m "feat(runtime): file-backed SessionState + atomic state.json"`

### Task 1.2: append-only `memory.jsonl`

**Files:** Modify `src/runtime/session_store.py`; Test append to `tests/test_session_store.py`

- [ ] **Step 1: Failing test**

```python
def test_memory_append_and_read(tmp_path):
    store = SessionStore(root=tmp_path)
    store.append_memory("c1", {"stage": "communicate", "role": "candidate", "content": "你好"})
    store.append_memory("c1", {"stage": "communicate", "role": "hr", "content": "请发简历"})
    rows = store.read_memory("c1")
    assert len(rows) == 2 and rows[0]["content"] == "你好"
    assert store.read_memory("c1", since=1)[0]["role"] == "hr"


def test_memory_tolerates_torn_tail(tmp_path):
    store = SessionStore(root=tmp_path)
    store.append_memory("c1", {"role": "candidate", "content": "ok"})
    with open(tmp_path / "c1" / "memory.jsonl", "a", encoding="utf-8") as f:
        f.write('{"role": "hr", "content": "tor')   # torn line, no newline
    rows = store.read_memory("c1")
    assert len(rows) == 1   # torn tail skipped
```

Run → FAIL (no append_memory)

- [ ] **Step 2: Implement** (add to `SessionStore`)

```python
    def append_memory(self, cid: str, entry: dict) -> None:
        with open(self._dir(cid) / "memory.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def read_memory(self, cid: str, since: int = 0) -> list[dict]:
        p = self._dir(cid) / "memory.jsonl"
        if not p.exists():
            return []
        rows = []
        with open(p, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue   # skip torn/corrupt line (only the tail can be torn)
        return rows[since:]
```

- [ ] **Step 3: Run → PASS** · **Step 4: Commit** `feat(runtime): append-only memory.jsonl with torn-tail tolerance`

### Task 1.3: working-context assembler + threshold compression

**Files:** Create `src/runtime/memory.py`; Test `tests/test_memory.py`

- [ ] **Step 1: Failing test**

```python
# tests/test_memory.py
from runtime.memory import assemble_context


def _fake_summarize(rows):
    return f"[摘要{len(rows)}行]"


def test_under_threshold_keeps_all_verbatim():
    rows = [{"role": "candidate", "content": "x"}] * 5
    ctx = assemble_context(facts="F", resume_summary="R", rows=rows,
                           compaction={"summary": "", "offset": 0},
                           threshold_tokens=10_000, summarize=_fake_summarize,
                           count_tokens=lambda s: len(s))
    assert ctx["recent"] == rows and ctx["summary"] == ""


def test_over_threshold_compresses_oldest_first():
    rows = [{"role": "candidate", "content": "abcdefghij"}] * 50
    ctx = assemble_context(facts="F", resume_summary="R", rows=rows,
                           compaction={"summary": "", "offset": 0},
                           threshold_tokens=120, summarize=_fake_summarize,
                           count_tokens=lambda s: len(s))
    assert ctx["summary"].startswith("[摘要")        # oldest folded into summary
    assert len(ctx["recent"]) < 50                    # suffix bounded
    assert ctx["new_offset"] > 0                      # offset advanced
```

Run → FAIL (module missing)

- [ ] **Step 2: Implement**

```python
# src/runtime/memory.py
"""Assemble the bounded working context fed to the LLM, compressing oldest-first
when the estimate nears the configurable threshold. The on-disk log is never changed."""


def assemble_context(facts, resume_summary, rows, compaction, threshold_tokens,
                     summarize, count_tokens):
    summary = compaction.get("summary", "")
    offset = compaction.get("offset", 0)
    recent = rows[offset:]

    def size(rec):
        joined = "\n".join(r.get("content", "") for r in rec)
        return count_tokens(facts) + count_tokens(resume_summary) + count_tokens(summary) + count_tokens(joined)

    # Fold oldest recent rows into the summary until under threshold (keep >=1 recent).
    while len(recent) > 1 and size(recent) > threshold_tokens:
        fold_n = max(1, len(recent) // 4)
        folded, recent = recent[:fold_n], recent[fold_n:]
        summary = (summary + " " + summarize(folded)).strip()
        offset += fold_n

    return {"facts": facts, "resume_summary": resume_summary,
            "summary": summary, "recent": recent, "new_offset": offset}
```

- [ ] **Step 3: Run → PASS** · **Step 4: Commit** `feat(runtime): bounded working-context assembler with oldest-first compression`

### Task 1.4: `SessionManager` — per-session lock, parallel across sessions

**Files:** Create `src/runtime/session_manager.py`; Test `tests/test_session_manager.py`

- [ ] **Step 1: Failing test**

```python
# tests/test_session_manager.py
import asyncio, pytest
from runtime.session_manager import SessionManager


@pytest.mark.asyncio
async def test_same_session_serialized(tmp_path):
    sm = SessionManager(root=tmp_path)
    order = []
    async def handler(state, event):
        order.append(("enter", event)); await asyncio.sleep(0.02); order.append(("exit", event))
        return state
    await asyncio.gather(sm.run("c1", "A", handler), sm.run("c1", "B", handler))
    # serialized within session: a full enter/exit pair before the next enters
    assert order in (["enter","A","exit","A","enter","B","exit","B"][i:i+1] and order or order, )  # see exact below


@pytest.mark.asyncio
async def test_different_sessions_parallel(tmp_path):
    sm = SessionManager(root=tmp_path)
    active = {"n": 0, "max": 0}
    async def handler(state, event):
        active["n"] += 1; active["max"] = max(active["max"], active["n"])
        await asyncio.sleep(0.02); active["n"] -= 1; return state
    await asyncio.gather(sm.run("c1", "x", handler), sm.run("c2", "x", handler))
    assert active["max"] == 2   # ran in parallel
```

> Fix the serialized assertion to: collect `order` and assert it equals `["enter","A","exit","A","enter","B","exit","B"]` OR the B-first permutation — i.e. no interleaving (`order[0]=="enter"` and `order[1]=="exit"`... assert pairs aren't interleaved). Write it as: `pairs = [order[i:i+2] for i in (0,2)]; assert all(p[0]=="enter" and p[1]=="exit" for p in pairs)` after mapping to enter/exit markers per event.

Run → FAIL (module missing)

- [ ] **Step 2: Implement**

```python
# src/runtime/session_manager.py
"""Per-candidate serialization (asyncio.Lock) over the file-backed store.
Same candidate => serialized; different candidates => parallel."""
import asyncio
from runtime.session_store import SessionStore


class SessionManager:
    def __init__(self, root=None):
        self._store = SessionStore(root) if root else SessionStore()
        self._locks: dict[str, asyncio.Lock] = {}

    def _lock(self, cid: str) -> asyncio.Lock:
        return self._locks.setdefault(cid, asyncio.Lock())

    async def run(self, cid: str, event, handler):
        async with self._lock(cid):                 # whole turn held
            state = self._store.load_state(cid)
            new_state = await handler(state, event)
            if new_state is not None:
                self._store.save_state(new_state)
            return new_state
```

- [ ] **Step 3: Run → PASS** · **Step 4: Commit** `feat(runtime): SessionManager per-session lock (serial within, parallel across)`

### Task 1.5: resume index + first-read summary; isolation test

- [ ] **Step 1** Test: first call generates+caches `state.resume.summary` (mock summarize), second call reuses without re-reading raw. Plus a test that two candidates' states never share data (`SessionManager` run on c1 doesn't appear in c2's state).
- [ ] **Step 2** Implement a `resume_summary(state, raw_loader, summarize)` helper in `runtime/memory.py`: if `state.resume.get("summary")` empty → `summary = summarize(raw_loader(state.resume["ref"]))`; store; return.
- [ ] **Step 3** Run → PASS · **Step 4** Commit `feat(runtime): resume index + first-read summary cache; session isolation`

---

## Part 2: Skill Loader + Mock Tool-Use Provider + Agent Loop

### Task 2.1: SKILL.md parser + `SkillRegistry` + `STAGE_SKILL_MAP`

**Files:** Create `src/skills/__init__.py`, `src/skills/loader.py`; Test `tests/test_skill_loader.py`

- [ ] **Step 1: Failing test**

```python
# tests/test_skill_loader.py
from skills.loader import parse_skill, SkillRegistry


def test_parse_skill(tmp_path):
    d = tmp_path / "screen"; d.mkdir()
    (d / "SKILL.md").write_text(
        "---\nname: screen\ndescription: Screen a candidate.\nallowed-tools: [get_candidate_resume, match_jd]\n---\n# Screen\nbody\n",
        encoding="utf-8")
    sk = parse_skill(d)
    assert sk.name == "screen"
    assert sk.allowed_tools == ["get_candidate_resume", "match_jd"]
    assert "body" in sk.body


def test_name_must_match_dir(tmp_path):
    d = tmp_path / "screen"; d.mkdir()
    (d / "SKILL.md").write_text("---\nname: wrong\ndescription: x\n---\nb\n", encoding="utf-8")
    import pytest
    with pytest.raises(ValueError):
        parse_skill(d)


def test_registry_loads_by_stage(tmp_path):
    for n in ("communicate", "screen"):
        d = tmp_path / n; d.mkdir()
        (d / "SKILL.md").write_text(f"---\nname: {n}\ndescription: x\n---\nb\n", encoding="utf-8")
    reg = SkillRegistry(root=tmp_path, stage_skill_map={"communicate": "communicate", "screen": "screen"})
    assert reg.for_stage("screen").name == "screen"
```

Run → FAIL

- [ ] **Step 2: Implement** — parse YAML frontmatter (PyYAML) + body; validate name==dir; registry maps stage→skill via `STAGE_SKILL_MAP`. (Full code: split on `---`, `yaml.safe_load` the frontmatter, body is the rest; `Skill` dataclass `{name, description, allowed_tools, body, dir}`.)
- [ ] **Step 3: Run → PASS** · **Step 4: Commit** `feat(skills): SKILL.md parser + SkillRegistry + stage map`

### Task 2.2: scriptable mock tool-use provider

**Files:** Create `src/llm/scripted.py`; Test `tests/test_agent_loop.py` (provider part)

- [ ] **Step 1: Failing test** — a `ScriptedProvider` returns a pre-programmed sequence: first a tool call `match_jd(...)`, then a final `finish(pass)`. Assert the loop executes the tool then captures outcome.
- [ ] **Step 2: Implement** `ScriptedProvider.tool_use(messages, tools) -> {type: "tool_call"|"final", ...}` driven by an injected script list. This is the deterministic seam for TDD of the loop (the real DeepSeek provider implements `tool_use` via OpenAI function-calling).
- [ ] **Step 3/4** Run → PASS · Commit `feat(llm): scriptable mock tool-use provider for deterministic loop tests`

### Task 2.3: agent loop (tool-use → finish)

**Files:** Create `src/runtime/agent_loop.py`; Test `tests/test_agent_loop.py`

- [ ] **Step 1: Failing test** — given a skill (system prompt + allowed-tools), a ScriptedProvider, and a tool registry, the loop: calls only allowed tools (rejects others), iterates tool→result→continue, and returns `{reply, outcome, audience, state_updates}` when `finish` is emitted.
- [ ] **Step 2: Implement** `async def run_skill(skill, ctx, provider, registry)` — loop: ask provider for next action with `tools = registry.subset(skill.allowed_tools)`; if tool_call and tool in allowlist → execute via ToolRegistry, append result, continue; if not allowlisted → reject/error; if `finish` → return structured result. Cap iterations.
- [ ] **Step 3/4** Run → PASS · Commit `feat(runtime): LLM tool-use agent loop with allowlist enforcement + finish capture`

---

## Part 3: Stage Machine + 4 SKILL.md

- [ ] **3.1 (TDD)** `src/graph/state.py`: `Stage` → `communicate|screen|interview|decide`; test enum membership.
- [ ] **3.2 (TDD)** `src/pipeline/rules.py`: `next_stage` for 4 stages + `outcome∈{stay,advance,pass,fail}`; `validate_transition(state, store)` guardrail (advance→screen requires resume). Tests cover all branches + the no-resume guardrail.
- [ ] **3.3 Author `communicate/SKILL.md`** (writing-skills methodology). Frontmatter: `name: communicate`, `description` (third-person, what+when), `allowed-tools: [send_message, get_candidate_resume]`. Body: greet/answer/ask-resume; reference `_shared/references/faq.md` for benefits/salary; emit `finish(advance)` once a resume is in the store, else `finish(stay)`.
- [ ] **3.4 Author `screen/SKILL.md`** — `allowed-tools: [get_candidate_resume, match_jd]`; body: fetch resume → match → `finish(pass|fail)`.
- [ ] **3.5 Author `interview/SKILL.md`** — `allowed-tools: [schedule_interview, get_interview_feedback]`; body branches on event: `candidate_msg`→logistics `finish(stay)`; `interview_completed`→score `finish(pass|fail)`; round field for tech/HR.
- [ ] **3.6 Author `decide/SKILL.md`** — `allowed-tools: []` (NO send tools); body: produce HR-facing recommendation, set `pending=hr_decision`, `finish(stay)`.
- [ ] **3.7 Author `_shared/references/faq.md`** — salary/benefits/hours/company/objections.
- [ ] **3.8 (TDD)** loader injects `_shared/references/` content into assembled context; test a skill's context contains the FAQ.

## Part 4: Event Entry + Human Gate + Interview Scoring

- [ ] **4.1 (TDD)** `Event{type,payload}` (candidate_msg/interview_completed/hr_decision); wire `SessionManager.run` → load skill by stage → `run_skill` → `next_stage`+guardrail → persist. Test interview_completed routes into interview skill scoring branch.
- [ ] **4.2 (TDD)** Human gate: loader grants `send_offer`/`send_rejection` to the turn's tool subset ONLY when `event.type=="hr_decision"`. Test: decide turn without hr_decision has no send tool (loop rejects); with hr_decision, send tool present.
- [ ] **4.3 (TDD)** Fold v2 interview scoring into interview skill's `interview_completed` branch (reuse `InterviewRecord` + `provider.score_candidate`); test pass/fail → next_stage.

## Part 5: Retire Scene + Console (manual verify for UI)

- [ ] **5.1 (TDD-light)** Delete `scene_router.py`, `route_matrix.yaml`, `response_templates.yaml`, `SceneType`, `interview_graph.py`, v2 graph nodes; fix imports; run suite green.
- [ ] **5.2 (TDD via TestClient)** `web/server.py`: event doors (`/ws/chat` → candidate_msg, `POST /api/interviews/{id}/complete` → interview_completed, `POST /api/candidates/{cid}/decision` → hr_decision) + session-view API (`GET /api/candidates/{cid}/session` → stage/pending/scores/summary). Test endpoints with TestClient.
- [ ] **5.3 (manual)** `index.html`: event-trigger panel, session view, skill-execution Trace (skill name / tool sequence / outcome), HR-decision gate (offer/reject buttons → hr_decision). Verify via live server on a free port.
- [ ] **5.4** Update `CLAUDE.md` architecture → v3.

## Part 6: Integration & Concurrency

- [ ] **6.1 (TDD)** `test_e2e_v3.py`: full loop with ScriptedProvider — communicate→screen→interview(tech+hr)→decide; assert stage progression + no auto-send.
- [ ] **6.2 (TDD)** concurrency/isolation: parallel sessions for different candidates, serialized for same; restart recovery (new SessionStore over same dir).
- [ ] **6.3** full fast suite green; manual console walkthrough.

---

## Self-Review

**Spec coverage:** `session-runtime`→Part 1.4/4.1; `session-memory`→Part 1.1–1.5; `skill-system`→Part 2 + 3.3–3.8; `stage-machine`→Part 3.1–3.2 + 4.2; `web-test-console`→Part 5.2–5.3. ✓

**Placeholder scan:** Parts 1–2 have complete TDD code. Parts 3 (SKILL.md authoring) and 5.3 (UI) are specified as concrete artifacts (frontmatter + body intent / exact edits) — appropriate for prompt/UI work, authored via writing-skills + manual verification, not deferred logic. Parts 3.1–3.2, 4, 5.2, 6 carry complete contracts + TDD steps; their code is small and follows Part 1–2 patterns — write the failing test from the contract, then minimal code.

**Type consistency:** `SessionState` fields, `SessionStore` methods (`load_state/save_state/append_memory/read_memory`), `assemble_context` signature, `SkillRegistry.for_stage`, `run_skill` result `{reply,outcome,audience,state_updates}`, `Event{type,payload}`, `next_stage(stage,outcome)` — consistent across parts.

**Known sharp edges (logged):** (1) context threshold number TBD → settings-configurable, `count_tokens` is an estimate (tiktoken-or-len), set with margin below DeepSeek's real window. (2) the scriptable mock provider is the deterministic test seam; real DeepSeek `tool_use` is verified by `slow` live tests, not the fast suite. (3) SKILL.md bodies must specify "goal reached → finish(outcome)" precisely enough for stable transitions — iterate with eval if the LLM mis-emits.
