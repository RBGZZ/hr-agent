# Bind JD Context And Optimize Test Bank Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a factual test bank and bind each candidate session to a structured JD context loaded locally by `jd_id`.

**Architecture:** Keep fixtures as the mock source of truth, with candidate-to-JD binding resolved by `CandidateStore`. The web server relays the resolved `jd_id` in candidate message events; the Agent client loads the full local JD before running the skill, stores it in `profile.json`, and appends an idempotent `jd_context` memory entry.

**Tech Stack:** Python 3.11, FastAPI WebSocket server, YAML fixtures, pytest, file-backed `SessionStore`, single Agent skill runtime.

---

## File Structure

- Modify `tests/test_data/fixtures/jds.yaml`: complete all JD records with description, benefits, and required recruiting fields.
- Modify `tests/test_data/fixtures/resumes.yaml`: migrate resume records toward `candidate_info`, add contact/job intention fields, isolate scenario hints under `test_meta`, and preserve JD binding.
- Create `tests/test_fixture_schema.py`: validates JD completeness, candidate information shape, test metadata isolation, and JD binding integrity.
- Modify `src/tools/datastore.py`: add fixture-shape compatibility helpers, candidate JD binding lookup, full bound JD retrieval, and Agent-visible resume shaping.
- Modify `tests/test_datastore.py`: covers binding lookup, full JD retrieval, new resume shape, and list candidate JD visibility.
- Modify `src/web/server.py`: validate/resolve `jd_id` for `hr_input` candidate messages before relaying to Agent.
- Modify `tests/test_ws_relay.py`: covers missing, matching, and mismatched `jd_id` in WebSocket relay.
- Modify `src/runtime/session_manager.py`: expose controlled profile/memory persistence hooks used by Agent client pre-turn JD binding.
- Create `src/runtime/jd_context.py`: loads local JD by `jd_id`, updates state profile, persists profile, and appends idempotent `jd_context` memory entries.
- Create `tests/test_jd_context.py`: unit tests for first bind, unchanged bind, changed bind, missing JD, and profile reload.
- Modify `src/agent_client/main.py`: call JD context binding before `Agent.turn()`.
- Modify `tests/test_agent_loop.py`: add a context injection test by monkeypatching `runtime.agent.run_skill`.
- Optionally modify `src/web/static/index.html`: show bound JD id/title in the Test Bank panel if `list_candidates()` exposes it.

---

### Task 1: Fixture Schema Validation Tests

**Files:**
- Create: `tests/test_fixture_schema.py`
- Read: `tests/test_data/fixtures/jds.yaml`
- Read: `tests/test_data/fixtures/resumes.yaml`

- [ ] **Step 1: Write failing fixture schema tests**

Create `tests/test_fixture_schema.py` with this full content:

```python
import re
import sys
from pathlib import Path

import yaml

src_dir = str(Path(__file__).parent.parent / "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

FIXTURES = Path(__file__).parent / "test_data" / "fixtures"
MONTH_RE = re.compile(r"^\d{4}-\d{2}$|^至今$")


def _load(name):
    return yaml.safe_load((FIXTURES / name).read_text(encoding="utf-8"))


def _candidate_info(resume):
    return resume.get("candidate_info", resume)


def _education_rows(info):
    return info.get("education", [])


def _experience_rows(info):
    return info.get("experience", [])


def _project_rows(info):
    return info.get("projects", [])


def _skills(info):
    return info.get("skills", [])


def _binding(resume):
    return resume.get("jd_binding", {}).get("jd_id") or resume.get("target_jd", "")


def test_all_jds_have_complete_recruiting_fields():
    jds = _load("jds.yaml")["jds"]
    assert len(jds) >= 16

    for jd in jds:
        assert jd.get("id"), jd
        assert jd.get("title"), jd["id"]
        assert jd.get("department"), jd["id"]
        assert jd.get("location"), jd["id"]

        salary = jd.get("salary_range", {})
        assert isinstance(salary.get("min"), int), jd["id"]
        assert isinstance(salary.get("max"), int), jd["id"]
        assert salary["min"] <= salary["max"], jd["id"]

        requirements = jd.get("requirements", {})
        assert requirements.get("education", {}).get("min_degree"), jd["id"]
        assert isinstance(requirements.get("experience_years_min"), int), jd["id"]
        assert requirements.get("must_have_skills"), jd["id"]
        assert "nice_to_have_skills" in requirements, jd["id"]

        assert isinstance(jd.get("description"), str) and jd["description"].strip(), jd["id"]
        assert isinstance(jd.get("benefits"), list) and jd["benefits"], jd["id"]


def test_all_resumes_have_candidate_information_facts():
    resumes = _load("resumes.yaml")["resumes"]
    assert len(resumes) >= 16

    for resume in resumes:
        info = _candidate_info(resume)
        basic = info.get("basic", {})
        assert basic.get("name"), resume["id"]
        assert basic.get("phone"), resume["id"]
        assert basic.get("email"), resume["id"]
        assert basic.get("location"), resume["id"]
        assert basic.get("current_status"), resume["id"]

        intention = info.get("job_intention", {})
        assert intention.get("expected_title"), resume["id"]
        assert intention.get("expected_city"), resume["id"]
        assert intention.get("availability"), resume["id"]

        assert _education_rows(info), resume["id"]
        assert _experience_rows(info) or _project_rows(info), resume["id"]
        assert _skills(info), resume["id"]


def test_resume_education_and_experience_dates_use_month_precision():
    resumes = _load("resumes.yaml")["resumes"]

    for resume in resumes:
        info = _candidate_info(resume)
        for row in _education_rows(info):
            start = str(row.get("start_date") or f'{row.get("start_year", "")}-09')
            end = str(row.get("end_date") or f'{row.get("end_year", "")}-06')
            assert MONTH_RE.match(start), (resume["id"], row)
            assert MONTH_RE.match(end), (resume["id"], row)
        for row in _experience_rows(info):
            assert MONTH_RE.match(str(row.get("start_date", ""))), (resume["id"], row)
            assert MONTH_RE.match(str(row.get("end_date", ""))), (resume["id"], row)


def test_resume_test_metadata_is_not_agent_visible():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    resume = store.get_resume("resume_01")
    rendered = str(resume)

    assert "test_meta" not in rendered
    assert "expected_match_level" not in rendered
    assert "hidden_risks" not in rendered


def test_every_candidate_binding_resolves_to_existing_jd():
    data = _load("resumes.yaml")
    jds = {jd["id"] for jd in _load("jds.yaml")["jds"]}

    for resume in data["resumes"]:
        jd_id = _binding(resume)
        assert jd_id, resume["id"]
        assert jd_id in jds, (resume["id"], jd_id)
```

- [ ] **Step 2: Run fixture schema tests to verify current failures**

Run:

```bash
python -m pytest tests/test_fixture_schema.py -v
```

Expected: FAIL. The first failures should point to incomplete JD descriptions/benefits and missing resume contact/job intention fields.

- [ ] **Step 3: Commit failing tests**

```bash
git add tests/test_fixture_schema.py
git commit -m "test: define fixture schema expectations"
```

---

### Task 2: CandidateStore Binding And Resume Compatibility

**Files:**
- Modify: `src/tools/datastore.py`
- Modify: `tests/test_datastore.py`

- [ ] **Step 1: Add failing CandidateStore tests**

Append these tests to `tests/test_datastore.py`:

```python
def test_store_resolves_candidate_jd_id_with_legacy_target_jd():
    store = CandidateStore()
    assert store.get_candidate_jd_id("resume_01") == "jd_01"


def test_store_get_target_jd_returns_full_jd():
    store = CandidateStore()
    jd = store.get_target_jd("resume_01")
    assert jd["id"] == "jd_01"
    assert jd["title"] == "高级Java开发工程师"
    assert "location" in jd
    assert "requirements" in jd
    assert "description" in jd
    assert "benefits" in jd


def test_store_get_resume_supports_candidate_info_shape():
    store = CandidateStore()
    original = store._candidates["resume_01"]
    store._candidates["resume_01"] = {
        "id": "resume_01",
        "candidate_info": {
            "basic": {
                "name": "测试候选人",
                "phone": "13800009999",
                "email": "test@example.com",
                "location": "杭州",
                "current_status": "在职-看机会",
            },
            "job_intention": {
                "expected_title": "高级Java开发工程师",
                "expected_city": "杭州",
                "availability": "1个月",
            },
            "education": [
                {
                    "school": "浙江大学",
                    "degree": "本科",
                    "major": "软件工程",
                    "start_date": "2010-09",
                    "end_date": "2014-06",
                }
            ],
            "experience": [
                {
                    "company": "阿里巴巴",
                    "title": "高级Java工程师",
                    "start_date": "2019-06",
                    "end_date": "至今",
                    "description": "负责交易链路",
                    "tech_stack": ["Java", "Spring Cloud"],
                }
            ],
            "projects": [],
            "skills": [{"name": "Java", "level": "精通", "years": 9}],
            "certifications": [],
        },
        "jd_binding": {"jd_id": "jd_01", "source": "fixture"},
        "test_meta": {"expected_match_level": "high"},
    }
    try:
        resume = store.get_resume("resume_01")
    finally:
        store._candidates["resume_01"] = original

    assert resume["parsed"]["basic"]["name"] == "测试候选人"
    assert resume["parsed"]["job_intention"]["expected_title"] == "高级Java开发工程师"
    assert resume["parsed"]["education"][0]["school"] == "浙江大学"
    assert "test_meta" not in str(resume)


def test_store_list_candidates_exposes_bound_jd_without_test_meta():
    store = CandidateStore()
    row = next(item for item in store.list_candidates() if item["id"] == "resume_01")
    assert row["jd_id"] == "jd_01"
    assert "jd_title" in row
    assert "test_meta" not in row
```

- [ ] **Step 2: Run CandidateStore tests to verify failures**

Run:

```bash
python -m pytest tests/test_datastore.py -v
```

Expected: FAIL with `AttributeError: 'CandidateStore' object has no attribute 'get_candidate_jd_id'` and missing keys in existing return values.

- [ ] **Step 3: Implement CandidateStore compatibility helpers**

Modify `src/tools/datastore.py` inside `CandidateStore` with these methods and call sites. Import `deepcopy` already exists at the top.

Add these methods above `get_target_jd()`:

```python
    def _candidate_info(self, c: dict) -> dict:
        return c.get("candidate_info", c)

    def get_candidate_jd_id(self, cid: str) -> str:
        c = self._candidates.get(cid)
        if not c:
            return ""
        binding = c.get("jd_binding", {})
        return binding.get("jd_id") or c.get("target_jd", "")
```

Replace `get_target_jd()` with:

```python
    def get_target_jd(self, cid: str) -> dict:
        """Return the full bound JD for a candidate."""
        jd_id = self.get_candidate_jd_id(cid)
        if not jd_id:
            return {}
        jd = self.get_jd(jd_id)
        if not jd:
            return {}
        bound = deepcopy(jd)
        bound["id"] = jd_id
        return bound
```

Replace `get_candidate()` with:

```python
    def get_candidate(self, cid: str) -> dict:
        c = self._candidates.get(cid, {})
        info = self._candidate_info(c)
        basic = info.get("basic", {})
        return {
            "candidate_id": cid,
            "name": basic.get("name", f"候选人{cid}"),
            "stage": self._stages.get(cid, "new_greeting"),
            "tags": [],
            "jd_id": self.get_candidate_jd_id(cid),
        }
```

Replace the start and return body of `get_resume()` with this compatible version:

```python
    def get_resume(self, cid: str) -> dict:
        c = self._candidates.get(cid)
        if not c:
            return {"resume_text": "", "parsed": {"education": [], "experience": [], "skills": []}}

        info = self._candidate_info(c)
        basic = info.get("basic", {})
        name = basic.get("name", f"候选人{cid}")
        edu = info.get("education", [])
        exp = info.get("experience", [])
        skills = info.get("skills", [])
        edu_str = ", ".join(f'{e.get("school","")}{e.get("degree","")}{e.get("major","")}' for e in edu[:1])
        exp_str = ", ".join(f'{e.get("company","")}{e.get("title","")}' for e in exp[:2])
        skill_str = "、".join(s.get("name", "") for s in skills[:5])
        resume_text = f"{name}：{edu_str}。{exp_str}。技能：{skill_str}"
        if not edu_str and not exp_str:
            resume_text = f"{name}的简历"
        return {
            "resume_text": resume_text,
            "parsed": {
                "basic": basic,
                "job_intention": info.get("job_intention", {}),
                "education": edu,
                "experience": exp,
                "skills": skills,
                "projects": info.get("projects", []),
                "certifications": info.get("certifications", []),
                "languages": info.get("languages", []),
                "additional": info.get("additional", {}),
                "jd_id": self.get_candidate_jd_id(cid),
            },
        }
```

Replace `has_resume()` with:

```python
    def has_resume(self, cid: str) -> bool:
        c = self._candidates.get(cid)
        if not c:
            return False
        info = self._candidate_info(c)
        return bool(info.get("skills", []))
```

Replace `list_candidates()` with:

```python
    def list_candidates(self) -> list[dict]:
        rows = []
        for rid, c in self._candidates.items():
            info = self._candidate_info(c)
            basic = info.get("basic", {})
            jd_id = self.get_candidate_jd_id(rid)
            jd = self._jds.get(jd_id, {})
            rows.append({
                "id": rid,
                "name": basic.get("name", f"候选人{rid}"),
                "profile": c.get("profile", c.get("test_meta", {}).get("scenario", "")),
                "skills": [s["name"] for s in info.get("skills", [])[:5]],
                "stage": self._stages.get(rid, "new_greeting"),
                "has_resume": self.has_resume(rid),
                "jd_id": jd_id,
                "jd_title": jd.get("title", ""),
            })
        return rows
```

- [ ] **Step 4: Run CandidateStore tests**

Run:

```bash
python -m pytest tests/test_datastore.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit CandidateStore changes**

```bash
git add src/tools/datastore.py tests/test_datastore.py
git commit -m "feat: resolve candidate jd binding in store"
```

---

### Task 3: WebSocket Candidate Message JD Relay

**Files:**
- Modify: `src/web/server.py`
- Modify: `tests/test_ws_relay.py`

- [ ] **Step 1: Add failing WebSocket relay tests**

Append these tests to `tests/test_ws_relay.py`:

```python
@pytest.mark.asyncio
async def test_candidate_msg_relay_includes_bound_jd_id():
    from web.server import app

    client = TestClient(app)

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            data = agent_ws.receive_json()
            assert data["type"] == "candidate_msg"
            assert data["cid"] == "resume_01"
            assert data["payload"]["text"] == "我想了解这个岗位"
            assert data["payload"]["jd_id"] == "jd_01"

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
            webui_ws.send_json({"type": "hr_input", "content": "我想了解这个岗位"})
            echo = webui_ws.receive_json()
            assert echo["type"] == "hr_echo"

    agent_task = asyncio.create_task(_run_ws(agent_side))
    await asyncio.sleep(0.2)
    await _run_ws(webui_side)
    await agent_task


@pytest.mark.asyncio
async def test_candidate_msg_relay_accepts_matching_client_jd_id():
    from web.server import app

    client = TestClient(app)

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            data = agent_ws.receive_json()
            assert data["payload"]["jd_id"] == "jd_01"

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
            webui_ws.send_json({"type": "hr_input", "content": "你好", "jd_id": "jd_01"})
            assert webui_ws.receive_json()["type"] == "hr_echo"

    agent_task = asyncio.create_task(_run_ws(agent_side))
    await asyncio.sleep(0.2)
    await _run_ws(webui_side)
    await agent_task


@pytest.mark.asyncio
async def test_candidate_msg_relay_rejects_mismatched_client_jd_id(monkeypatch):
    import web.server as server
    from web.server import app

    relayed = []

    async def fake_relay(cid, event):
        relayed.append((cid, event))
        return True

    monkeypatch.setattr(server, "_relay_to_agent", fake_relay)

    client = TestClient(app)
    with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
        webui_ws.send_json({"type": "hr_input", "content": "你好", "jd_id": "jd_02"})
        error = webui_ws.receive_json()

    assert error["type"] == "error"
    assert "jd_id" in error["message"]
    assert relayed == []
```

- [ ] **Step 2: Run the new WebSocket relay tests to verify failures**

Run:

```bash
python -m pytest tests/test_ws_relay.py::test_candidate_msg_relay_includes_bound_jd_id tests/test_ws_relay.py::test_candidate_msg_relay_accepts_matching_client_jd_id tests/test_ws_relay.py::test_candidate_msg_relay_rejects_mismatched_client_jd_id -v
```

Expected: FAIL because the relayed payload only contains `text` and mismatches are not validated.

- [ ] **Step 3: Implement JD id resolution in `hr_input` relay**

In `src/web/server.py`, inside the `elif msg_type == "hr_input":` branch, after the blank-content check and before `append_conversation`, insert:

```python
                store = get_store()
                resolved_jd_id = store.get_candidate_jd_id(candidate_id)
                supplied_jd_id = raw.get("jd_id", "")
                if supplied_jd_id and resolved_jd_id and supplied_jd_id != resolved_jd_id:
                    await send_event({
                        "type": "error",
                        "message": f"jd_id mismatch: candidate is bound to {resolved_jd_id}",
                    })
                    continue
```

In the same branch, replace the existing `get_store().append_conversation(...)` call with:

```python
                store.append_conversation(
                    candidate_id,
                    role="candidate",
                    content=content,
                    source="webui",
                    meta={"jd_id": resolved_jd_id} if resolved_jd_id else {},
                )
```

Replace the relayed event payload:

```python
                        "payload": {"text": content},
```

with:

```python
                        "payload": {"text": content, "jd_id": resolved_jd_id},
```

- [ ] **Step 4: Run WebSocket relay tests**

Run:

```bash
python -m pytest tests/test_ws_relay.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit WebSocket relay changes**

```bash
git add src/web/server.py tests/test_ws_relay.py
git commit -m "feat: relay bound jd id with candidate messages"
```

---

### Task 4: Runtime JD Context Binding Helper

**Files:**
- Create: `src/runtime/jd_context.py`
- Modify: `src/runtime/session_manager.py`
- Create: `tests/test_jd_context.py`

- [ ] **Step 1: Add failing JD context unit tests**

Create `tests/test_jd_context.py` with this content:

```python
import json
import sys
from pathlib import Path

import pytest

src_dir = str(Path(__file__).parent.parent / "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from runtime.agent import Event
from runtime.jd_context import ensure_jd_context
from runtime.session_store import SessionState, SessionStore


def test_ensure_jd_context_persists_profile_and_memory_on_first_bind(tmp_path):
    store = SessionStore(root=tmp_path)
    state = SessionState(candidate_id="resume_01", current_stage="screen")
    event = Event(type="candidate_msg", payload={"jd_id": "jd_01", "text": "你好"})

    changed = ensure_jd_context(state, event, store)

    assert changed is True
    assert state.profile["jd"]["id"] == "jd_01"
    assert state.profile["jd"]["title"] == "高级Java开发工程师"

    profile = store.load_profile("resume_01")
    assert profile["jd"]["id"] == "jd_01"

    rows = store.read_memory("resume_01")
    assert len(rows) == 1
    assert rows[0]["role"] == "system"
    assert rows[0]["type"] == "jd_context"
    assert rows[0]["stage"] == "screen"
    assert rows[0]["jd"]["id"] == "jd_01"


def test_ensure_jd_context_is_idempotent_for_same_jd(tmp_path):
    store = SessionStore(root=tmp_path)
    state = SessionState(candidate_id="resume_01", current_stage="screen")
    event = Event(type="candidate_msg", payload={"jd_id": "jd_01"})

    first = ensure_jd_context(state, event, store)
    second = ensure_jd_context(state, event, store)

    assert first is True
    assert second is False
    assert len(store.read_memory("resume_01")) == 1


def test_ensure_jd_context_appends_when_jd_changes(tmp_path):
    store = SessionStore(root=tmp_path)
    state = SessionState(candidate_id="resume_01", current_stage="screen")

    ensure_jd_context(state, Event(type="candidate_msg", payload={"jd_id": "jd_01"}), store)
    changed = ensure_jd_context(state, Event(type="candidate_msg", payload={"jd_id": "jd_02"}), store)

    assert changed is True
    rows = store.read_memory("resume_01")
    assert [row["jd"]["id"] for row in rows] == ["jd_01", "jd_02"]
    assert store.load_profile("resume_01")["jd"]["id"] == "jd_02"


def test_ensure_jd_context_uses_existing_profile_jd_when_event_has_no_jd(tmp_path):
    store = SessionStore(root=tmp_path)
    store.save_profile("resume_01", {"jd": {"id": "jd_01", "title": "缓存JD"}})
    state = store.load_state("resume_01")

    changed = ensure_jd_context(state, Event(type="stage_entered", payload={}), store)

    assert changed is False
    assert state.profile["jd"]["id"] == "jd_01"
    assert store.read_memory("resume_01") == []


def test_ensure_jd_context_raises_for_unknown_jd(tmp_path):
    store = SessionStore(root=tmp_path)
    state = SessionState(candidate_id="resume_01", current_stage="screen")

    with pytest.raises(ValueError, match="Unknown jd_id"):
        ensure_jd_context(state, Event(type="candidate_msg", payload={"jd_id": "missing"}), store)
```

- [ ] **Step 2: Run JD context tests to verify import failure**

Run:

```bash
python -m pytest tests/test_jd_context.py -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'runtime.jd_context'`.

- [ ] **Step 3: Expose controlled persistence hooks on SessionManager**

Modify `src/runtime/session_manager.py` by adding these methods to `SessionManager` after `_lock()`:

```python
    @property
    def store(self) -> SessionStore:
        return self._store

    def save_profile(self, cid: str, profile: dict) -> None:
        self._store.save_profile(cid, profile)

    def append_memory(self, cid: str, entry: dict) -> None:
        self._store.append_memory(cid, entry)
```

- [ ] **Step 4: Implement `runtime.jd_context`**

Create `src/runtime/jd_context.py` with this content:

```python
"""Bind local JD fixture context into session profile and memory."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone

from runtime.agent import Event
from runtime.session_store import SessionState, SessionStore
from tools.datastore import get_store


def _event_jd_id(event: Event) -> str:
    payload = event.payload or {}
    return payload.get("jd_id", "")


def _jd_summary(jd: dict) -> str:
    salary = jd.get("salary_range", {})
    salary_text = ""
    if salary:
        salary_text = f"{salary.get('min', '?')}-{salary.get('max', '?')}"
    return (
        f"本会话绑定JD：{jd.get('title', '')}，"
        f"{jd.get('location', '')}，"
        f"{salary_text}，"
        f"核心要求：{_must_skill_names(jd)}"
    ).strip("，")


def _must_skill_names(jd: dict) -> str:
    skills = jd.get("requirements", {}).get("must_have_skills", [])
    names = []
    for skill in skills:
        if isinstance(skill, dict):
            names.append(skill.get("name", ""))
        else:
            names.append(str(skill))
    return "、".join(name for name in names if name)


def _memory_entry(state: SessionState, jd: dict) -> dict:
    return {
        "role": "system",
        "type": "jd_context",
        "stage": state.current_stage,
        "content": _jd_summary(jd),
        "jd": deepcopy(jd),
        "ts": datetime.now(timezone.utc).isoformat(),
    }


def ensure_jd_context(state: SessionState, event: Event, store: SessionStore) -> bool:
    """Ensure state.profile['jd'] contains the full local JD for event.payload.jd_id.

    Returns True when a new memory jd_context entry was appended.
    """
    jd_id = _event_jd_id(event)
    if not jd_id:
        return False

    current_id = state.profile.get("jd", {}).get("id", "")
    jd = deepcopy(get_store().get_jd(jd_id))
    if not jd:
        raise ValueError(f"Unknown jd_id: {jd_id}")
    jd["id"] = jd_id

    changed = current_id != jd_id
    state.profile["jd"] = jd
    store.save_profile(state.candidate_id, state.profile)

    if changed:
        entry = _memory_entry(state, jd)
        store.append_memory(state.candidate_id, entry)
        state.conversation.append(entry)

    return changed
```

- [ ] **Step 5: Run JD context tests**

Run:

```bash
python -m pytest tests/test_jd_context.py -v
```

Expected: PASS.

- [ ] **Step 6: Run session store tests**

Run:

```bash
python -m pytest tests/test_session_store.py tests/test_session_manager.py -v
```

Expected: PASS.

- [ ] **Step 7: Commit JD context helper**

```bash
git add src/runtime/jd_context.py src/runtime/session_manager.py tests/test_jd_context.py
git commit -m "feat: persist structured jd context in sessions"
```

---

### Task 5: Agent Client Pre-Turn JD Loading And Skill Context Injection

**Files:**
- Modify: `src/agent_client/main.py`
- Modify: `tests/test_agent_loop.py`

- [ ] **Step 1: Add failing Agent skill context test**

Append this test to `tests/test_agent_loop.py`:

```python
@pytest.mark.asyncio
async def test_agent_turn_injects_structured_jd_info_from_profile(monkeypatch):
    from runtime.agent import Agent, Event
    from runtime.session_store import SessionState
    from skills.loader import Skill

    captured = {}

    async def fake_run_skill(skill, ctx, provider, tools, allowed_tools, required_tools, http_executor=None):
        captured["ctx"] = ctx
        return {"outcome": "stay", "reply": "", "work_log": [], "tool_calls": []}

    class Skills:
        def for_stage(self, stage):
            return Skill(name="screen", description="", allowed_tools=[], required_tools=[], body="screen")

        def shared_references(self):
            return {}

    monkeypatch.setattr("runtime.agent.run_skill", fake_run_skill)

    state = SessionState(
        candidate_id="resume_01",
        current_stage="screen",
        profile={
            "jd": {
                "id": "jd_01",
                "title": "高级Java开发工程师",
                "location": "杭州",
                "salary_range": {"min": 30000, "max": 45000},
                "requirements": {"experience_years_min": 5},
                "description": "负责电商核心交易链路",
                "benefits": ["五险一金"],
            }
        },
    )
    agent = Agent(Skills(), provider=None, tools=None, has_resume_fn=lambda s: True)

    await agent.turn(state, Event(type="candidate_msg", payload={"jd_id": "jd_01"}))

    jd_info = captured["ctx"]["jd_info"]
    assert jd_info["id"] == "jd_01"
    assert jd_info["title"] == "高级Java开发工程师"
    assert jd_info["location"] == "杭州"
    assert jd_info["salary_range"]["min"] == 30000
    assert jd_info["requirements"]["experience_years_min"] == 5
    assert jd_info["description"]
    assert jd_info["benefits"]
```

- [ ] **Step 2: Run the new Agent context test**

Run:

```bash
python -m pytest tests/test_agent_loop.py::test_agent_turn_injects_structured_jd_info_from_profile -v
```

Expected: PASS because `Agent.turn()` already injects `state.profile["jd"]` as `ctx["jd_info"]`. If it fails due to local `Skill` signature differences, inspect existing `tests/test_agent_loop.py` and align the `Skill(...)` constructor with that file.

- [ ] **Step 3: Add JD context binding call to Agent client**

Modify `src/agent_client/main.py`.

Add this import near the existing runtime imports:

```python
from runtime.jd_context import ensure_jd_context
```

Inside `AgentClient._run_turn()`, in the nested `handler(state, _event)` function, insert this before `new_state, result = await self.agent.turn(state, _event)`:

```python
                ensure_jd_context(state, _event, self.sessions.store)
```

The surrounding block should become:

```python
                await self.emit_log(ws, cid, "turn", "Agent turn started", {
                    "stage": state.current_stage,
                    "event_type": _event.type,
                })
                ensure_jd_context(state, _event, self.sessions.store)
                new_state, result = await self.agent.turn(state, _event)
```

- [ ] **Step 4: Add an AgentClient-focused unit test**

Create this test at the end of `tests/test_agent_client_stage_entry.py`:

```python
@pytest.mark.asyncio
async def test_agent_client_binds_jd_context_before_turn(monkeypatch, tmp_path):
    import agent_client.main as main
    from runtime.agent import Event
    from runtime.session_manager import SessionManager

    class WS:
        def __init__(self):
            self.sent = []

        async def send(self, payload):
            self.sent.append(payload)

    class FakeAgent:
        async def turn(self, state, event):
            assert state.profile["jd"]["id"] == "jd_01"
            return state, {
                "outcome": "stay",
                "reply": "",
                "skill": "screen",
                "prior_stage": "screen",
                "next_stage": "screen",
                "tool_calls": [],
                "work_log": [],
            }

    client = main.AgentClient.__new__(main.AgentClient)
    client.sessions = SessionManager(root=tmp_path)
    client.agent = FakeAgent()

    async def fake_emit_log(ws, cid, kind, label, payload=None):
        return None

    client.emit_log = fake_emit_log

    state, result = await client._run_turn(WS(), "resume_01", Event("candidate_msg", {"jd_id": "jd_01"}))

    assert state.profile["jd"]["title"] == "高级Java开发工程师"
    assert result["outcome"] == "stay"
```

- [ ] **Step 5: Run Agent tests**

Run:

```bash
python -m pytest tests/test_agent_loop.py tests/test_agent_client_stage_entry.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit Agent client integration**

```bash
git add src/agent_client/main.py tests/test_agent_loop.py tests/test_agent_client_stage_entry.py
git commit -m "feat: load jd context before agent turns"
```

---

### Task 6: Test Bank Data Migration

**Files:**
- Modify: `tests/test_data/fixtures/jds.yaml`
- Modify: `tests/test_data/fixtures/resumes.yaml`

- [ ] **Step 1: Normalize JD fixtures**

Edit `tests/test_data/fixtures/jds.yaml` so every JD has these keys:

```yaml
    title: "岗位名称"
    department: "部门"
    location: "城市"
    requirements:
      education: {min_degree: "学历", preferred_major: "专业方向"}
      experience_years_min: 0
      must_have_skills:
        - {name: "技能", level: "熟练", years: 1}
      nice_to_have_skills: []
    salary_range: {min: 15000, max: 25000}
    benefits: ["五险一金"]
    description: "用一句或多句说明岗位职责、业务场景、关键挑战和协作对象。"
```

For existing JDs, preserve current `title`, `department`, `location`, `salary_range`, `requirements`, and `interview_process`. Fill missing `description` and `benefits` using the existing title/requirements:

```yaml
  - id: jd_05
    description: "负责核心 Web 产品的 React 与 TypeScript 开发，参与前端架构演进、性能优化和工程化建设，支撑高频业务页面稳定迭代。"
    benefits: ["五险一金", "弹性工作制", "餐补", "年度体检"]

  - id: jd_06
    description: "负责云原生基础设施、CI/CD流水线和可观测性平台建设，提升研发交付效率和线上系统稳定性。"
    benefits: ["五险一金", "在家办公津贴", "补充商业保险", "年度体检"]

  - id: jd_07
    description: "负责机器学习模型研发、训练优化和业务落地，围绕推荐、搜索或大模型场景持续提升算法效果。"
    benefits: ["五险一金", "论文发表支持", "GPU资源", "弹性工作制"]

  - id: jd_08
    description: "负责技术平台类产品规划、需求分析、数据洞察和跨团队推进，连接业务、研发和运营团队交付可衡量的产品价值。"
    benefits: ["五险一金", "期权", "补充商业保险", "年度体检"]

  - id: jd_09
    description: "负责创新业务的前后端开发，参与需求拆解、系统设计、接口开发和上线运维，要求能独立推进小型产品闭环。"
    benefits: ["五险一金", "弹性工作制", "餐补", "技术分享"]

  - id: jd_10
    description: "负责移动端核心功能开发、性能优化和线上质量保障，参与客户端架构演进并与产品设计团队紧密协作。"
    benefits: ["五险一金", "弹性工作制", "年度体检", "交通补贴"]

  - id: jd_11
    description: "负责自动化测试平台、测试工具和质量效率体系建设，覆盖接口、UI、性能和持续集成场景。"
    benefits: ["五险一金", "带薪年假12天", "年度体检", "学习津贴"]

  - id: jd_12
    description: "负责企业 Web 安全、渗透测试、安全工具开发和风险治理，推动漏洞发现、修复跟进和安全体系建设。"
    benefits: ["五险一金", "补充商业保险", "安全竞赛支持", "年度体检"]

  - id: jd_13
    description: "负责数据库架构设计、性能优化、备份恢复和高可用建设，保障核心业务数据库稳定运行。"
    benefits: ["五险一金", "带薪年假12天", "值班补贴", "年度体检"]

  - id: jd_14
    description: "负责 Linux 服务器运维、监控告警、脚本自动化和故障响应，保障业务系统稳定运行。"
    benefits: ["五险一金", "值班补贴", "餐补", "年度体检"]

  - id: jd_15
    description: "负责技术团队管理、技术战略规划、架构治理和跨部门协同，推动研发效能、团队建设和业务目标达成。"
    benefits: ["五险一金", "补充商业保险", "期权", "带薪年假20天"]

  - id: jd_16
    description: "负责 C++ 高性能系统开发、Linux 系统编程和底层性能优化，参与基础架构关键模块设计与稳定性建设。"
    benefits: ["五险一金", "补充商业保险", "年度体检", "技术分享"]
```

- [ ] **Step 2: Migrate resume fixtures to factual candidate information**

Run this deterministic migration script from the repo root. It preserves existing top-level legacy fields, adds Agent-visible `candidate_info`, adds `jd_binding`, and moves the old `profile` text into `test_meta.scenario`.

```bash
python - <<'PY'
from copy import deepcopy
from pathlib import Path

import yaml

resume_path = Path("tests/test_data/fixtures/resumes.yaml")
jd_path = Path("tests/test_data/fixtures/jds.yaml")

resumes_doc = yaml.safe_load(resume_path.read_text(encoding="utf-8"))
jds = {jd["id"]: jd for jd in yaml.safe_load(jd_path.read_text(encoding="utf-8"))["jds"]}

replacements = {
    "高匹配": "核心经历与目标岗位要求接近",
    "严重不匹配": "当前经历与目标岗位方向差异较大",
    "经验年限不足": "工作年限低于目标岗位要求",
    "能力溢出": "管理或架构职责高于目标岗位常规职责",
    "稳定性风险": "近年任职周期较短",
    "职位降级": "从管理岗位回到个人贡献岗位",
    "薪资倒挂": "期望薪资高于目标岗位薪资上限",
}


def month_start(row):
    if row.get("start_date"):
        return str(row["start_date"])
    year = row.get("start_year")
    return f"{year}-09" if year else ""


def month_end(row):
    if row.get("end_date"):
        return str(row["end_date"])
    year = row.get("end_year")
    return f"{year}-06" if year else ""


def clean_scenario(text):
    text = text or ""
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


def education_rows(rows):
    migrated = []
    for row in rows or []:
        item = {
            "school": row.get("school", ""),
            "degree": row.get("degree", ""),
            "major": row.get("major", ""),
            "start_date": month_start(row),
            "end_date": month_end(row),
        }
        if row.get("gpa"):
            item["gpa"] = row["gpa"]
        if row.get("honors"):
            item["honors"] = row["honors"]
        migrated.append(item)
    return migrated


def self_evaluation(resume, jd):
    basic = resume.get("basic", {})
    skills = [skill.get("name", "") for skill in resume.get("skills", [])[:4]]
    companies = [exp.get("company", "") for exp in resume.get("experience", [])[:2]]
    target = jd.get("title", "目标岗位")
    skill_text = "、".join(name for name in skills if name) or "相关专业技能"
    company_text = "、".join(name for name in companies if name) or "项目实践"
    return f"{basic.get('name', '候选人')}具备{skill_text}经验，主要经历来自{company_text}。当前求职方向为{target}，可结合JD要求进一步评估匹配度。"


for index, resume in enumerate(resumes_doc["resumes"], start=1):
    basic = resume.get("basic", {})
    salary = resume.get("salary", {})
    other = resume.get("other", {})
    jd_id = resume.get("jd_binding", {}).get("jd_id") or resume.get("target_jd", "")
    jd = jds.get(jd_id, {})

    resume["candidate_info"] = {
        "basic": {
            "name": basic.get("name", ""),
            "phone": f"138000000{index:02d}",
            "email": f"resume_{index:02d}@example.com",
            "location": basic.get("location", ""),
            "current_status": basic.get("current_status", ""),
        },
        "job_intention": {
            "expected_title": jd.get("title", ""),
            "expected_city": jd.get("location", basic.get("location", "")),
            "expected_salary_range": {
                "min": salary.get("expected_monthly_min", 0),
                "max": salary.get("expected_monthly_max", 0),
            },
            "availability": other.get("availability", "1个月"),
        },
        "links": deepcopy(resume.get("links", {})),
        "education": education_rows(resume.get("education", [])),
        "experience": deepcopy(resume.get("experience", [])),
        "projects": deepcopy(resume.get("projects", [])),
        "skills": deepcopy(resume.get("skills", [])),
        "certifications": deepcopy(resume.get("certifications", [])),
        "languages": deepcopy(resume.get("languages", [])),
        "additional": {
            "self_evaluation": self_evaluation(resume, jd),
            "awards": deepcopy(resume.get("awards", [])),
        },
    }
    resume["jd_binding"] = {"jd_id": jd_id, "source": "fixture"}
    resume["test_meta"] = {
        "scenario": clean_scenario(resume.get("profile", "")),
    }

resume_path.write_text(
    yaml.safe_dump(resumes_doc, allow_unicode=True, sort_keys=False),
    encoding="utf-8",
)
PY
```

The script uses these exact judgment-word replacements in `test_meta.scenario` and does not place those labels under `candidate_info`:

```text
高匹配 -> 核心经历与目标岗位要求接近
严重不匹配 -> 当前经历与目标岗位方向差异较大
经验年限不足 -> 工作年限低于目标岗位要求
能力溢出 -> 管理或架构职责高于目标岗位常规职责
稳定性风险 -> 近年任职周期较短
职位降级 -> 从管理岗位回到个人贡献岗位
薪资倒挂 -> 期望薪资高于目标岗位薪资上限
```

Remove `age` and `gender` from `candidate_info.basic`. Leave legacy `basic.age` and `basic.gender` untouched during the compatibility phase so old tests do not break.

- [ ] **Step 3: Run fixture schema tests**

Run:

```bash
python -m pytest tests/test_fixture_schema.py -v
```

Expected: PASS.

- [ ] **Step 4: Run datastore tests**

Run:

```bash
python -m pytest tests/test_datastore.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit fixture migration**

```bash
git add tests/test_data/fixtures/jds.yaml tests/test_data/fixtures/resumes.yaml tests/test_fixture_schema.py
git commit -m "data: factualize resumes and complete jd fixtures"
```

---

### Task 7: Test Bank View Bound JD Visibility

**Files:**
- Modify: `src/web/static/index.html`
- Test: existing API and WebSocket tests

- [ ] **Step 1: Verify `/api/candidates` exposes JD fields**

Run:

```bash
python - <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, str(Path('src').resolve()))
from tools.datastore import CandidateStore
row = CandidateStore().list_candidates()[0]
print(row)
assert 'jd_id' in row
assert 'jd_title' in row
PY
```

Expected: printed candidate row includes `jd_id` and `jd_title`.

- [ ] **Step 2: Update the Test Bank candidate row rendering**

In `src/web/static/index.html`, find the JavaScript that renders candidate rows from `/api/candidates`. Add the JD title/id to the row's secondary text using the existing compact style. The rendered row should include this expression in the candidate item markup:

```javascript
${c.jd_title ? `｜JD: ${c.jd_title}` : c.jd_id ? `｜JD: ${c.jd_id}` : ""}
```

Do not change the WebSocket protocol or add new UI controls.

- [ ] **Step 3: Run WebSocket/API tests**

Run:

```bash
python -m pytest tests/test_ws_relay.py tests/test_datastore.py -v
```

Expected: PASS.

- [ ] **Step 4: Commit Test Bank display change**

```bash
git add src/web/static/index.html
git commit -m "ui: show bound jd in test bank"
```

---

### Task 8: Full Verification And OpenSpec Task Sync

**Files:**
- Modify: `openspec/changes/bind-jd-context-and-optimize-test-bank/tasks.md`

- [ ] **Step 1: Run fast test suite**

Run:

```bash
python -m pytest -m "not slow and not requires_api_key"
```

Expected: PASS.

- [ ] **Step 2: Smoke test JD context persistence**

Run this script:

```bash
python - <<'PY'
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path('src').resolve()))

from runtime.agent import Event
from runtime.jd_context import ensure_jd_context
from runtime.session_store import SessionState, SessionStore

root = Path('sessions_smoke')
if root.exists():
    shutil.rmtree(root)

store = SessionStore(root=root)
state = SessionState(candidate_id='resume_01', current_stage='screen')
ensure_jd_context(state, Event('candidate_msg', {'jd_id': 'jd_01'}), store)
ensure_jd_context(state, Event('candidate_msg', {'jd_id': 'jd_01'}), store)

profile = json.loads((root / 'resume_01' / 'profile.json').read_text(encoding='utf-8'))
memory = (root / 'resume_01' / 'memory.jsonl').read_text(encoding='utf-8').strip().splitlines()

assert profile['jd']['id'] == 'jd_01'
assert len(memory) == 1
assert json.loads(memory[0])['type'] == 'jd_context'

shutil.rmtree(root)
print('smoke ok')
PY
```

Expected: prints `smoke ok`.

- [ ] **Step 3: Update OpenSpec task checkboxes**

In `openspec/changes/bind-jd-context-and-optimize-test-bank/tasks.md`, mark completed tasks as `[x]` after implementation. Keep any task unchecked if a verification step did not run.

- [ ] **Step 4: Run OpenSpec status**

Run:

```bash
openspec.cmd status --change "bind-jd-context-and-optimize-test-bank"
```

Expected: OpenSpec still reports all planning artifacts complete.

- [ ] **Step 5: Commit final task status**

```bash
git add openspec/changes/bind-jd-context-and-optimize-test-bank/tasks.md
git commit -m "docs: update jd context change task status"
```

---

## Self-Review

Spec coverage:

- `test-bank-fixtures`: covered by Tasks 1 and 6.
- `candidate-store`: covered by Task 2.
- `session-runtime`: covered by Tasks 3, 4, and 5.
- `layered-memory`: covered by Task 4 and Task 8 smoke test.
- `web-test-console`: covered by Tasks 3 and 7.

Placeholder scan:

- This plan avoids empty placeholder tokens and undefined future work language.
- Code steps include concrete code snippets or exact edit expressions.
- Data migration uses deterministic transformation rules for all resume records.

Type consistency:

- JD binding uses `jd_binding.jd_id` with fallback to `target_jd`.
- Runtime event type remains `Event(type, payload)`.
- Profile JD path is consistently `state.profile["jd"]`.
- Memory entry type is consistently `jd_context`.
