# Refactor Client Server Architecture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the candidate-platform-Agent test architecture where the platform is the source of truth, Agent only talks to candidates through the platform, and every successful Agent platform-data fetch is persisted locally under `sessions/{cid}/backup/`.

**Architecture:** `src/web/server.py` remains the lightweight platform simulator: it owns candidate facts, chat history, resume submission signals, Agent trace snapshots, WebSocket routing, and HTTP tool execution. `src/agent_client/` runs the Agent process: it receives platform events over one WebSocket, calls platform tools through HTTP, and writes persistent backups after successful candidate-data tool calls. WebUI is a candidate-view test console: it sends candidate actions to the platform and renders platform-forwarded Agent trace.

**Tech Stack:** Python 3.11, FastAPI, Starlette TestClient, WebSocket JSON, `httpx.AsyncClient`, file-backed JSON backups, vanilla HTML/JS, pytest.

---

## File Structure

- Modify `src/tools/datastore.py`: add platform-owned conversation history, resume-submission state, Agent snapshot, and Agent trace storage helpers.
- Modify `src/tools/communication.py`: make `send_message` and `get_conversation_history` use the platform store.
- Modify `src/web/server.py`: route `send_resume` to `resume_available`, persist candidate messages and Agent traces, forward Agent messages only through platform tool calls, and remove dead imports/code.
- Modify `src/runtime/agent.py`: remove direct `CandidateStore` access and allow `resume_available` in the event model.
- Modify `src/agent_client/main.py`: remove direct `CandidateStore` access, send `turn_start`, `turn_done`, and `turn_error`, and use platform-only data access.
- Create `src/agent_client/backup.py`: persistent backup writer for candidate data fetched from the platform.
- Modify `src/agent_client/tool_http.py`: replace cache reads with platform-first HTTP calls and persistent backup writes.
- Modify `src/web/static/index.html`: send resume as a platform signal, handle `turn_done`, and remove corrupted UI text.
- Modify `tests/test_server_endpoints.py`: cover platform tool API, conversation persistence, and message forwarding.
- Modify `tests/test_ws_relay.py`: cover `resume_available`, `turn_done`, and no fabricated resume text.
- Modify `tests/test_server_decoupled.py`: enforce no Agent runtime imports in server and no CandidateStore imports in Agent code.
- Create `tests/test_agent_persistent_backup.py`: cover backup file mapping, UTF-8 JSON, atomic persistence, and platform-first behavior.

---

### Task 1: Platform Store Owns Conversation And Trace

**Files:**
- Modify: `src/tools/datastore.py`
- Test: `tests/test_server_endpoints.py`

- [ ] **Step 1: Write failing store tests**

Add these tests to `tests/test_server_endpoints.py`:

```python
def test_platform_store_persists_conversation_history():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    store.append_conversation(
        "resume_01",
        role="candidate",
        content="你好，我想了解岗位",
        source="webui",
    )
    store.append_conversation(
        "resume_01",
        role="agent",
        content="你好，可以先看看你的简历吗",
        source="agent",
    )

    history = store.get_conversation("resume_01", limit=10)

    assert [m["role"] for m in history] == ["candidate", "agent"]
    assert history[0]["content"] == "你好，我想了解岗位"
    assert history[1]["source"] == "agent"
    assert "ts" in history[0]


def test_platform_store_persists_agent_snapshot_and_trace():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    snapshot = {
        "stage": "screen",
        "scores": {"screen": {"score": 85}},
        "pending": "",
    }
    trace = {
        "type": "turn_done",
        "cid": "resume_01",
        "stage": "screen",
        "tool_calls": [{"name": "get_candidate_resume"}],
    }

    store.save_agent_snapshot("resume_01", snapshot)
    store.append_agent_trace("resume_01", trace)

    assert store.get_agent_snapshot("resume_01") == snapshot
    assert store.get_agent_trace("resume_01") == [trace]


def test_platform_store_marks_resume_submitted():
    from tools.datastore import CandidateStore

    store = CandidateStore()
    store.mark_resume_submitted("resume_01", resume_id="resume_01")

    submission = store.get_resume_submission("resume_01")

    assert submission["resume_id"] == "resume_01"
    assert submission["source"] == "platform"
    assert "submitted_at" in submission
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
python -m pytest tests/test_server_endpoints.py::test_platform_store_persists_conversation_history tests/test_server_endpoints.py::test_platform_store_persists_agent_snapshot_and_trace tests/test_server_endpoints.py::test_platform_store_marks_resume_submitted -v
```

Expected: FAIL with `AttributeError` for missing `append_conversation`, `save_agent_snapshot`, or `mark_resume_submitted`.

- [ ] **Step 3: Implement platform store helpers**

In `src/tools/datastore.py`, inside `CandidateStore.__init__`, add these fields:

```python
self._conversation: dict[str, list[dict]] = {}
self._agent_snapshots: dict[str, dict] = {}
self._agent_trace: dict[str, list[dict]] = {}
self._resume_submissions: dict[str, dict] = {}
```

In the `CandidateStore` class, add these methods:

```python
    def append_conversation(
        self,
        cid: str,
        role: str,
        content: str,
        source: str = "platform",
        meta: dict | None = None,
    ) -> dict:
        entry = {
            "role": role,
            "content": content,
            "source": source,
            "ts": datetime.now(timezone.utc).isoformat(),
        }
        if meta:
            entry["meta"] = meta
        self._conversation.setdefault(cid, []).append(entry)
        return entry

    def get_conversation(self, cid: str, limit: int = 20) -> list[dict]:
        rows = self._conversation.get(cid, [])
        if limit <= 0:
            return list(rows)
        return list(rows[-limit:])

    def mark_resume_submitted(self, cid: str, resume_id: str | None = None) -> dict:
        submission = {
            "resume_id": resume_id or cid,
            "source": "platform",
            "submitted_at": datetime.now(timezone.utc).isoformat(),
        }
        self._resume_submissions[cid] = submission
        return submission

    def get_resume_submission(self, cid: str) -> dict:
        return self._resume_submissions.get(cid, {})

    def save_agent_snapshot(self, cid: str, snapshot: dict) -> None:
        self._agent_snapshots[cid] = dict(snapshot)

    def get_agent_snapshot(self, cid: str) -> dict:
        return dict(self._agent_snapshots.get(cid, {}))

    def append_agent_trace(self, cid: str, trace: dict) -> None:
        self._agent_trace.setdefault(cid, []).append(dict(trace))

    def get_agent_trace(self, cid: str, limit: int = 20) -> list[dict]:
        rows = self._agent_trace.get(cid, [])
        if limit <= 0:
            return list(rows)
        return list(rows[-limit:])
```

- [ ] **Step 4: Run tests and verify pass**

Run:

```bash
python -m pytest tests/test_server_endpoints.py::test_platform_store_persists_conversation_history tests/test_server_endpoints.py::test_platform_store_persists_agent_snapshot_and_trace tests/test_server_endpoints.py::test_platform_store_marks_resume_submitted -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/tools/datastore.py tests/test_server_endpoints.py
git commit -m "feat: add platform conversation and trace store"
```

---

### Task 2: Platform Tool API Persists Messages

**Files:**
- Modify: `src/tools/communication.py`
- Modify: `src/web/server.py`
- Test: `tests/test_server_endpoints.py`

- [ ] **Step 1: Write failing tool endpoint tests**

Add these tests to `tests/test_server_endpoints.py`:

```python
def test_send_message_tool_persists_platform_conversation():
    from fastapi.testclient import TestClient
    from web.server import app

    client = TestClient(app)

    resp = client.post(
        "/api/tools/send_message",
        json={"candidate_id": "resume_01", "content": "你好，请发简历"},
    )
    history_resp = client.post(
        "/api/tools/get_conversation_history",
        json={"candidate_id": "resume_01", "limit": 5},
    )

    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    history = history_resp.json()["data"]["messages"]
    assert history[-1]["role"] == "agent"
    assert history[-1]["content"] == "你好，请发简历"


def test_get_conversation_history_tool_returns_candidate_messages():
    from fastapi.testclient import TestClient
    from tools.datastore import get_store
    from web.server import app

    get_store().append_conversation(
        "resume_02",
        role="candidate",
        content="我已经投递简历",
        source="webui",
    )
    client = TestClient(app)

    resp = client.post(
        "/api/tools/get_conversation_history",
        json={"candidate_id": "resume_02", "limit": 5},
    )

    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.json()["data"]["messages"][-1]["content"] == "我已经投递简历"
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
python -m pytest tests/test_server_endpoints.py::test_send_message_tool_persists_platform_conversation tests/test_server_endpoints.py::test_get_conversation_history_tool_returns_candidate_messages -v
```

Expected: FAIL because `send_message` does not persist conversation and `get_conversation_history` currently lacks a valid `get_store` import or backing store method.

- [ ] **Step 3: Implement communication tools against platform store**

Replace `src/tools/communication.py` with this implementation:

```python
"""Communication tools - platform-owned candidate communication."""
from tools import tool
from tools.base import ToolResult
from tools.datastore import get_store


@tool(name="send_message", description="发送消息给候选人", tags=["comm", "write"])
async def send_message(candidate_id: str, content: str) -> ToolResult:
    store = get_store()
    message = store.append_conversation(
        candidate_id,
        role="agent",
        content=content,
        source="agent",
    )
    return ToolResult.ok(
        {"candidate_id": candidate_id, "sent": True, "message": message},
        summary=f"message sent ({len(content)} chars)",
    )


@tool(name="get_conversation_history", description="获取对话历史", tags=["comm", "read"])
async def get_conversation_history(candidate_id: str, limit: int = 20) -> ToolResult:
    store = get_store()
    msgs = store.get_conversation(candidate_id, limit)
    return ToolResult.ok({"messages": msgs}, summary=f"{len(msgs)} messages")


@tool(name="send_greeting", description="发送打招呼", tags=["comm", "write"])
async def send_greeting(candidate_id: str) -> ToolResult:
    return await send_message(
        candidate_id=candidate_id,
        content="您好，看到您的简历认为您很适合我们当前在招的岗位，方便聊聊吗？",
    )


@tool(name="send_offer", description="发送 offer（仅在 HR 决策授权后本轮可用）", tags=["comm", "write"])
async def send_offer(candidate_id: str, content: str) -> ToolResult:
    store = get_store()
    message = store.append_conversation(
        candidate_id,
        role="agent",
        content=content,
        source="agent",
        meta={"decision": "offer"},
    )
    return ToolResult.ok(
        {"candidate_id": candidate_id, "offer_sent": True, "message": message},
        summary="offer sent",
    )


@tool(name="send_rejection", description="发送拒信（仅在 HR 决策授权后本轮可用）", tags=["comm", "write"])
async def send_rejection(candidate_id: str, content: str) -> ToolResult:
    store = get_store()
    message = store.append_conversation(
        candidate_id,
        role="agent",
        content=content,
        source="agent",
        meta={"decision": "reject"},
    )
    return ToolResult.ok(
        {"candidate_id": candidate_id, "rejection_sent": True, "message": message},
        summary="rejection sent",
    )
```

- [ ] **Step 4: Forward platform send_message results to WebUI**

In `src/web/server.py`, inside `tool_endpoint`, immediately after `result = await tools.execute(tool_name, **body)`, add:

```python
        if tool_name in {"send_message", "send_offer", "send_rejection"} and result.status == "ok":
            cid = body.get("candidate_id", "")
            content = body.get("content", "")
            webui = _webui_connections.get(cid)
            if webui and content:
                await webui.send_json({
                    "type": "platform_message",
                    "candidate_id": cid,
                    "role": "agent",
                    "content": content,
                })
```

Keep the existing response shape below that block.

- [ ] **Step 5: Run tests and verify pass**

Run:

```bash
python -m pytest tests/test_server_endpoints.py::test_send_message_tool_persists_platform_conversation tests/test_server_endpoints.py::test_get_conversation_history_tool_returns_candidate_messages -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/tools/communication.py src/web/server.py tests/test_server_endpoints.py
git commit -m "feat: persist platform conversation messages"
```

---

### Task 3: WebSocket Resume Signal And Turn Trace

**Files:**
- Modify: `src/web/server.py`
- Modify: `tests/test_ws_relay.py`

- [ ] **Step 1: Update failing relay tests**

Replace the old turn-result relay test in `tests/test_ws_relay.py` with the current `turn_done` contract and add a resume signal test:

```python
@pytest.mark.asyncio
async def test_send_resume_relayed_as_resume_available():
    from web.server import app
    client = TestClient(app)

    async def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            data = agent_ws.receive_json()
            assert data["type"] == "resume_available"
            assert data["cid"] == "resume_01"
            assert data["payload"]["resume_id"] == "resume_01"
            assert data["payload"]["source"] == "platform"

    async def webui_side():
        await asyncio.sleep(0.2)
        with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
            webui_ws.send_json({"type": "send_resume"})
            ack = webui_ws.receive_json()
            assert ack["type"] == "resume_submitted"
            assert "鏁" not in json.dumps(ack, ensure_ascii=False)

    await asyncio.gather(agent_side(), webui_side())


@pytest.mark.asyncio
async def test_turn_done_relayed_to_webui_and_saved_as_trace():
    from tools.datastore import get_store
    from web.server import app
    client = TestClient(app)

    turn = {
        "type": "turn_done",
        "cid": "resume_02",
        "reply": "匹配度85分",
        "stage": "screen",
        "outcome": "pass",
        "scores": {"screen": {"score": 85}},
        "pending": "",
        "tool_calls": [{"name": "get_candidate_resume"}],
    }

    async def webui_side():
        with client.websocket_connect("/ws/chat/resume_02") as webui_ws:
            data = webui_ws.receive_json()
            assert data["type"] == "turn_done"
            assert data["reply"] == "匹配度85分"
            assert data["stage"] == "screen"

    async def agent_side():
        await asyncio.sleep(0.2)
        with client.websocket_connect("/ws/agent") as agent_ws:
            agent_ws.send_json(turn)

    await asyncio.gather(webui_side(), agent_side())

    assert get_store().get_agent_snapshot("resume_02")["stage"] == "screen"
    assert get_store().get_agent_trace("resume_02")[-1]["type"] == "turn_done"
```

- [ ] **Step 2: Run tests and verify failure**

Run this old-cache residual scan:

```bash
python -m pytest tests/test_ws_relay.py::test_send_resume_relayed_as_resume_available tests/test_ws_relay.py::test_turn_done_relayed_to_webui_and_saved_as_trace -v
```

Expected: FAIL because `send_resume` still emits a corrupted candidate message and `turn_done` trace is not saved.

- [ ] **Step 3: Implement resume_available routing**

In `src/web/server.py`, replace the current `if msg_type == "send_resume":` branch with:

```python
            if msg_type == "send_resume":
                submission = get_store().mark_resume_submitted(candidate_id, resume_id=candidate_id)
                await send_event({
                    "type": "resume_submitted",
                    "candidate_id": candidate_id,
                    "resume_id": submission["resume_id"],
                    "role": "candidate",
                })
                relayed = await _relay_to_agent(candidate_id, {
                    "type": "resume_available",
                    "cid": candidate_id,
                    "payload": {
                        "resume_id": submission["resume_id"],
                        "source": submission["source"],
                    },
                })
                if not relayed:
                    await send_event({"type": "turn_error", "error": "Agent not connected"})
```

- [ ] **Step 4: Persist candidate messages before relay**

In the `hr_input` branch of `src/web/server.py`, before `await send_event({"type": "hr_echo", ...})`, add:

```python
                get_store().append_conversation(
                    candidate_id,
                    role="candidate",
                    content=content,
                    source="webui",
                )
```

Replace the corrupted empty-input error message with:

```python
                    await send_event({"type": "error", "message": "请输入候选人消息"})
```

- [ ] **Step 5: Save turn trace in `/ws/agent`**

In `src/web/server.py`, inside `ws_agent`, replace the `if t in ("turn_done", "turn_start", "turn_error"):` block with:

```python
            if t in ("turn_done", "turn_start", "turn_error"):
                if t == "turn_done":
                    get_store().save_agent_snapshot(cid, {
                        "stage": raw.get("stage", ""),
                        "skill": raw.get("skill", ""),
                        "outcome": raw.get("outcome", ""),
                        "pending": raw.get("pending", ""),
                        "scores": raw.get("scores", {}),
                        "state_snapshot": raw.get("state_snapshot", {}),
                    })
                    get_store().append_agent_trace(cid, raw)
                webui = _webui_connections.get(cid)
                if webui:
                    await webui.send_json(raw)
```

- [ ] **Step 6: Run relay tests**

Run:

```bash
python -m pytest tests/test_ws_relay.py::test_send_resume_relayed_as_resume_available tests/test_ws_relay.py::test_turn_done_relayed_to_webui_and_saved_as_trace -v
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/web/server.py tests/test_ws_relay.py
git commit -m "feat: route resume submissions as platform events"
```

---

### Task 4: Agent Stops Reading CandidateStore

**Files:**
- Modify: `src/runtime/agent.py`
- Modify: `src/agent_client/main.py`
- Modify: `tests/test_server_decoupled.py`

- [ ] **Step 1: Write failing import-guard tests**

Add these tests to `tests/test_server_decoupled.py`:

```python
def test_runtime_agent_does_not_import_candidate_store():
    import ast
    from pathlib import Path

    agent_path = Path(__file__).parent.parent / "src" / "runtime" / "agent.py"
    tree = ast.parse(agent_path.read_text(encoding="utf-8"))

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.module != "tools.datastore"
        if isinstance(node, ast.Import):
            assert all(alias.name != "tools.datastore" for alias in node.names)


def test_agent_client_does_not_import_candidate_store():
    import ast
    from pathlib import Path

    main_path = Path(__file__).parent.parent / "src" / "agent_client" / "main.py"
    tree = ast.parse(main_path.read_text(encoding="utf-8"))

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.module != "tools.datastore"
        if isinstance(node, ast.Import):
            assert all(alias.name != "tools.datastore" for alias in node.names)
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
python -m pytest tests/test_server_decoupled.py::test_runtime_agent_does_not_import_candidate_store tests/test_server_decoupled.py::test_agent_client_does_not_import_candidate_store -v
```

Expected: FAIL because `runtime/agent.py` and `agent_client/main.py` currently import `tools.datastore`.

- [ ] **Step 3: Remove CandidateStore access from Agent**

In `src/runtime/agent.py`, remove this block:

```python
        from tools.datastore import get_store
        if not state.profile.get("name"):
            cinfo = get_store().get_candidate(state.candidate_id)
            state.profile["name"] = cinfo.get("name", "")
```

Replace the `candidate_info` part of `ctx` with:

```python
            "candidate_info": {
                "name": state.profile.get("name", ""),
                "candidate_id": state.candidate_id,
                "current_stage": state.current_stage,
                "data_source": "platform_api_required",
            },
```

Update the `Event` comment:

```python
    type: str  # candidate_msg | resume_available | interview_submitted | hr_decision
```

- [ ] **Step 4: Remove CandidateStore access from Agent Client**

In `src/agent_client/main.py`, remove:

```python
from tools.datastore import get_store
```

In `AgentClient.__init__`, replace the `has_resume_fn` argument with:

```python
            has_resume_fn=lambda s: bool(s.resume or s.profile.get("resume")),
```

- [ ] **Step 5: Run import guard tests**

Run:

```bash
python -m pytest tests/test_server_decoupled.py::test_runtime_agent_does_not_import_candidate_store tests/test_server_decoupled.py::test_agent_client_does_not_import_candidate_store -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/runtime/agent.py src/agent_client/main.py tests/test_server_decoupled.py
git commit -m "refactor: enforce platform-only candidate data access"
```

---

### Task 5: Persistent Agent Backup

**Files:**
- Create: `src/agent_client/backup.py`
- Modify: `src/agent_client/tool_http.py`
- Test: `tests/test_agent_persistent_backup.py`

- [ ] **Step 1: Write failing backup tests**

Create `tests/test_agent_persistent_backup.py`:

```python
import json
from pathlib import Path

import pytest


def test_backup_store_writes_utf8_json_atomically(tmp_path):
    from agent_client.backup import BackupStore

    store = BackupStore(root=tmp_path)
    store.write(
        "resume_01",
        "get_candidate_resume",
        {"resume_text": "张三：Java 工程师"},
    )

    path = tmp_path / "resume_01" / "backup" / "resume.json"
    assert path.exists()
    body = json.loads(path.read_text(encoding="utf-8"))
    assert body["data"]["resume_text"] == "张三：Java 工程师"
    assert "backed_up_at" in body
    assert not Path(str(path) + ".tmp").exists()


def test_backup_store_maps_platform_data_tools(tmp_path):
    from agent_client.backup import BackupStore

    store = BackupStore(root=tmp_path)
    cases = {
        "get_candidate_state": "candidate_profile.json",
        "get_candidate_resume": "resume.json",
        "get_conversation_history": "conversation_history.json",
        "match_jd": "match.json",
        "get_target_jd": "jd.json",
        "get_interview_feedback": "interview_records.json",
    }

    for tool_name, filename in cases.items():
        store.write("resume_02", tool_name, {"tool": tool_name})
        assert (tmp_path / "resume_02" / "backup" / filename).exists()


def test_backup_store_ignores_non_candidate_data_tool(tmp_path):
    from agent_client.backup import BackupStore

    store = BackupStore(root=tmp_path)
    store.write("resume_01", "send_message", {"sent": True})

    assert not (tmp_path / "resume_01" / "backup" / "send_message.json").exists()


@pytest.mark.asyncio
async def test_http_tool_executor_always_calls_platform_and_writes_backup(tmp_path):
    import httpx
    from agent_client.tool_http import HttpToolExecutor

    calls = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "data": {"resume_text": "李四：Python 工程师"},
                "summary": "resume fetched",
                "duration_ms": 3,
            },
        )

    transport = httpx.MockTransport(handler)
    executor = HttpToolExecutor(
        base_url="http://platform.test",
        backup_root=tmp_path,
        client=httpx.AsyncClient(transport=transport),
    )

    await executor.execute("get_candidate_resume", candidate_id="resume_03")
    await executor.execute("get_candidate_resume", candidate_id="resume_03")
    await executor.close()

    assert len(calls) == 2
    path = tmp_path / "resume_03" / "backup" / "resume.json"
    assert json.loads(path.read_text(encoding="utf-8"))["data"]["resume_text"] == "李四：Python 工程师"
```

- [ ] **Step 2: Run backup tests and verify failure**

Run:

```bash
python -m pytest tests/test_agent_persistent_backup.py -v
```

Expected: FAIL because `agent_client.backup` does not exist and `HttpToolExecutor` does not accept `backup_root` or injected `client`.

- [ ] **Step 3: Create `BackupStore`**

Create `src/agent_client/backup.py`:

```python
"""Persistent Agent backup for platform data responses."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

SESSION_ROOT = Path(__file__).parent.parent.parent / "sessions"

TOOL_BACKUP_MAP = {
    "get_candidate_state": "candidate_profile.json",
    "get_candidate_resume": "resume.json",
    "get_conversation_history": "conversation_history.json",
    "match_jd": "match.json",
    "get_target_jd": "jd.json",
    "get_interview_feedback": "interview_records.json",
}


class BackupStore:
    def __init__(self, root: Path = SESSION_ROOT):
        self.root = Path(root)

    def _backup_dir(self, cid: str) -> Path:
        path = self.root / cid / "backup"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def write(self, cid: str, tool_name: str, data: dict) -> None:
        filename = TOOL_BACKUP_MAP.get(tool_name)
        if not cid or not filename:
            return
        path = self._backup_dir(cid) / filename
        payload = {
            "backed_up_at": datetime.now(timezone.utc).isoformat(),
            "source": "platform",
            "tool_name": tool_name,
            "data": data,
        }
        tmp = Path(str(path) + ".tmp")
        with open(tmp, "w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
```

- [ ] **Step 4: Update HTTP tool executor**

Replace `src/agent_client/tool_http.py` with:

```python
"""HTTP tool executor - calls Server /api/tools/{name} and persists backups."""
import httpx

from agent_client.backup import BackupStore

TOOL_SERVER_URL = "http://localhost:8080"


class HttpToolExecutor:
    def __init__(self, base_url=TOOL_SERVER_URL, backup_root=None, client=None):
        self.base_url = base_url.rstrip("/")
        self.backup = BackupStore(root=backup_root) if backup_root else BackupStore()
        self._client = client or httpx.AsyncClient(timeout=httpx.Timeout(10.0))

    async def execute(self, name, **params):
        cid = params.get("candidate_id", "")
        url = f"{self.base_url}/api/tools/{name}"
        try:
            resp = await self._client.post(url, json=params)
            body = resp.json()
            if cid and body.get("status") == "ok":
                self.backup.write(cid, name, body.get("data", {}))
            return body
        except Exception as exc:
            return {
                "status": "error",
                "data": {"error": f"Tool execution failed: {exc}"},
                "summary": "",
                "duration_ms": 0,
            }

    async def close(self):
        await self._client.aclose()
```

- [ ] **Step 5: Remove old cache import usage**

Search:

```bash
rg -n "CacheStore|agent_client.cache|sessions/.*/cache|cached_at" src tests
```

Expected after implementation: no production references to the old cache reader, old cache directory, or old timestamp field.

- [ ] **Step 6: Run backup tests**

Run:

```bash
python -m pytest tests/test_agent_persistent_backup.py -v
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/agent_client/backup.py src/agent_client/tool_http.py tests/test_agent_persistent_backup.py
git commit -m "feat: persist agent platform data backups"
```

---

### Task 6: Agent Turn Lifecycle And Error Events

**Files:**
- Modify: `src/agent_client/main.py`
- Test: `tests/test_ws_relay.py`

- [ ] **Step 1: Write lifecycle payload expectations**

Add this assertion block to the `turn_done` relay test in `tests/test_ws_relay.py`:

```python
            assert "tool_calls" in data
            assert "scores" in data
            assert "state_snapshot" in data
```

Add a dedicated error-event shape test:

```python
@pytest.mark.asyncio
async def test_turn_error_relayed_to_webui():
    from web.server import app
    client = TestClient(app)

    async def webui_side():
        with client.websocket_connect("/ws/chat/resume_04") as webui_ws:
            data = webui_ws.receive_json()
            assert data["type"] == "turn_error"
            assert data["cid"] == "resume_04"
            assert "error" in data

    async def agent_side():
        await asyncio.sleep(0.2)
        with client.websocket_connect("/ws/agent") as agent_ws:
            agent_ws.send_json({
                "type": "turn_error",
                "cid": "resume_04",
                "error": "boom",
                "stage": "screen",
            })

    await asyncio.gather(webui_side(), agent_side())
```

- [ ] **Step 2: Run lifecycle tests**

Run:

```bash
python -m pytest tests/test_ws_relay.py::test_turn_done_relayed_to_webui_and_saved_as_trace tests/test_ws_relay.py::test_turn_error_relayed_to_webui -v
```

Expected: `turn_error` relay should pass after Task 3; payload-shape assertions may fail if Agent emits incomplete `turn_done`.

- [ ] **Step 3: Normalize Agent Client error payload**

In `src/agent_client/main.py`, replace the exception `await ws.send(json.dumps({...}))` block with:

```python
                await ws.send(json.dumps({
                    "type": "turn_error",
                    "cid": cid,
                    "error": str(e),
                    "reply": f"Internal error: {e}",
                    "stage": state.current_stage,
                    "outcome": "stay",
                    "tool_calls": [],
                    "scores": state.scores,
                    "state_snapshot": {
                        "candidate_name": state.profile.get("name", ""),
                        "has_resume": bool(state.profile.get("resume") or state.resume),
                    },
                }, ensure_ascii=False))
```

- [ ] **Step 4: Ensure turn_start includes event type**

Keep this `turn_start` shape in `src/agent_client/main.py`:

```python
        await ws.send(json.dumps({
            "type": "turn_start",
            "cid": cid,
            "stage": "",
            "event_type": event_type,
        }, ensure_ascii=False))
```

- [ ] **Step 5: Run lifecycle tests**

Run:

```bash
python -m pytest tests/test_ws_relay.py::test_turn_done_relayed_to_webui_and_saved_as_trace tests/test_ws_relay.py::test_turn_error_relayed_to_webui -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/agent_client/main.py tests/test_ws_relay.py
git commit -m "fix: normalize agent turn lifecycle events"
```

---

### Task 7: WebUI Sends Platform Signals And Handles Platform Messages

**Files:**
- Modify: `src/web/static/index.html`

- [ ] **Step 1: Replace send resume behavior**

In `src/web/static/index.html`, keep `sendResume()` sending only the platform signal:

```javascript
function sendResume(){
  if(isRunning||!ws||ws.readyState!==1)return;
  isRunning=true;
  $sb.disabled=true;
  $d.className="conn-dot bsy";
  $dl.textContent="发送简历中...";
  sendTimer=setTimeout(()=>{
    if(isRunning){
      isRunning=false;
      $sb.disabled=false;
      $d.className="conn-dot off";
      $dl.textContent="超时";
      showToast("发送简历超时，请重试");
    }
  },15000);
  ws.send(JSON.stringify({type:"send_resume",cid:selCid}));
}
```

- [ ] **Step 2: Handle platform resume ack**

In the `handle(ev)` switch, add:

```javascript
    case"resume_submitted":
      addChat("ag","已提交简历");
      break;
```

- [ ] **Step 3: Handle platform Agent messages**

In the `handle(ev)` switch, add:

```javascript
    case"platform_message":
      addChat("hr",ev.content||"");
      break;
```

- [ ] **Step 4: Keep turn_done as trace source**

Inside the `case "turn_done":` branch, set `_lastTurnResult` before rendering:

```javascript
      _lastTurnResult=ev;
```

Place it immediately after `removeLoading();`.

- [ ] **Step 5: Remove corrupted visible text**

Run:

```bash
rg -n "鏁|閺|鉂|馃|鈻|鈴|鈫" src/web/static/index.html src/web/server.py
```

Expected: no matches after removing corrupted text from visible UI strings and server messages.

- [ ] **Step 6: Manual browser check**

Start the system:

```bash
cd src
python -m web.server
```

In a second terminal:

```bash
cd src
python -u agent_client/main.py
```

Open:

```text
http://localhost:8080/
```

Expected:
- Chinese text renders correctly.
- Clicking "发简历" shows "已提交简历".
- Trace shows `turn_start` and `turn_done` when Agent is connected.

- [ ] **Step 7: Commit**

```bash
git add src/web/static/index.html
git commit -m "fix: send resume as platform signal in webui"
```

---

### Task 8: End-To-End Regression Tests

**Files:**
- Modify: `tests/test_ws_relay.py`
- Modify: `tests/test_server_endpoints.py`
- Test command only for existing files

- [ ] **Step 1: Add platform-only resume E2E test**

Add this to `tests/test_ws_relay.py`:

```python
@pytest.mark.asyncio
async def test_resume_signal_then_agent_fetches_resume_tool_endpoint():
    from fastapi.testclient import TestClient
    from web.server import app

    client = TestClient(app)

    with client.websocket_connect("/ws/agent") as agent_ws:
        with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
            webui_ws.send_json({"type": "send_resume"})
            ack = webui_ws.receive_json()
            event = agent_ws.receive_json()

            assert ack["type"] == "resume_submitted"
            assert event["type"] == "resume_available"

            resp = client.post(
                "/api/tools/get_candidate_resume",
                json={"candidate_id": event["cid"]},
            )

            assert resp.status_code == 200
            assert resp.json()["status"] == "ok"
            assert "resume_text" in resp.json()["data"]
```

- [ ] **Step 2: Add no fabricated resume text regression**

Add this to `tests/test_ws_relay.py`:

```python
@pytest.mark.asyncio
async def test_send_resume_does_not_send_candidate_msg_to_agent():
    from fastapi.testclient import TestClient
    from web.server import app

    client = TestClient(app)

    with client.websocket_connect("/ws/agent") as agent_ws:
        with client.websocket_connect("/ws/chat/resume_01") as webui_ws:
            webui_ws.send_json({"type": "send_resume"})
            webui_ws.receive_json()
            event = agent_ws.receive_json()

            assert event["type"] == "resume_available"
            assert event["payload"] == {"resume_id": "resume_01", "source": "platform"}
```

- [ ] **Step 3: Run focused regression tests**

Run:

```bash
python -m pytest tests/test_server_endpoints.py tests/test_ws_relay.py tests/test_server_decoupled.py tests/test_agent_persistent_backup.py -v
```

Expected: PASS.

- [ ] **Step 4: Run full quick test suite**

Run:

```bash
python -m pytest -m "not slow and not requires_api_key"
```

Expected: PASS. If unrelated existing tests fail, capture the failing test names and error summaries before making any additional changes.

- [ ] **Step 5: Commit**

```bash
git add tests/test_ws_relay.py tests/test_server_endpoints.py tests/test_server_decoupled.py tests/test_agent_persistent_backup.py
git commit -m "test: cover platform-only resume and backup flow"
```

---

## Self-Review

**Spec coverage:**
- Platform source of truth is covered by Tasks 1, 2, 3, and 4.
- Candidate and Agent communicate only through platform is covered by Tasks 2, 3, and 7.
- `send_resume` as platform signal and `resume_available` event is covered by Tasks 3, 7, and 8.
- Persistent local backup under `sessions/{cid}/backup/` is covered by Task 5.
- No direct `CandidateStore` access from Agent is covered by Task 4.
- Trace persistence and WebUI trace forwarding are covered by Tasks 3, 6, and 7.

**Placeholder scan:**
- No step relies on unspecified behavior.
- Every code-changing step includes concrete code or exact replacement text.
- Every test step includes exact pytest commands and expected outcomes.

**Type consistency:**
- Event names use `candidate_msg`, `resume_available`, `interview_submitted`, `hr_decision`, `turn_start`, `turn_done`, and `turn_error`.
- Backup files use `backed_up_at`, `source`, `tool_name`, and `data`.
- Platform messages forwarded to WebUI use `type="platform_message"`, `role="agent"`, and `content`.
