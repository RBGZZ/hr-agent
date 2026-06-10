# Layered Memory System Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 激活三层持久化记忆——L1 state.json + L2 profile.json + L3 memory.jsonl，对话持久化到文件，启动时加载到内存

**Architecture:** SessionState 新增 conversation/profile 字段，handler 每轮追加对话到 memory.jsonl + 内存，agent.py ctx 从 state 读（不再调 CandidateStore），CandidateStore 移除对话存储职责

**Tech Stack:** Python 3.11+, JSONL 追加写入, SessionStore 原子写入, FastAPI/WebSocket

---

## File Map

```
MODIFY  src/runtime/session_store.py     ← SessionState + load/save_profile + load_state增强
MODIFY  src/runtime/agent.py             ← ctx 从 state.conversation + state.profile 读取
MODIFY  src/web/server.py                ← handler 写入 memory.jsonl，conversation API 改源
MODIFY  src/tools/communication.py       ← send_message 简化（只返回状态）
MODIFY  src/tools/datastore.py           ← 移除 conversation 方法
MODIFY  tests/test_session_store.py      ← 新增 profile + conversation 加载测试
MODIFY  tests/test_datastore.py          ← 移除 conversation 测试
MODIFY  tests/test_web_v3.py             ← 更新 conversation API 数据源
```

---

### Task 1: SessionState 扩展 + SessionStore 增强

**Files:**
- Modify: `src/runtime/session_store.py`
- Test: `tests/test_session_store.py`

- [ ] **Step 1.1: 添加 SessionState 新字段测试**

Add to `tests/test_session_store.py`:

```python
def test_state_has_conversation_and_profile_defaults():
    state = SessionState(candidate_id="c1")
    assert state.conversation == []
    assert state.profile == {}

def test_load_state_loads_memory_into_conversation(tmp_path):
    store = SessionStore(root=tmp_path)
    store.append_memory("c1", {"role": "candidate", "content": "你好", "stage": "screen"})
    store.append_memory("c1", {"role": "hr", "content": "请发简历", "stage": "screen"})
    state = store.load_state("c1")
    assert len(state.conversation) == 2
    assert state.conversation[0]["role"] == "candidate"
    assert state.conversation[1]["content"] == "请发简历"

def test_load_and_save_profile(tmp_path):
    store = SessionStore(root=tmp_path)
    profile = {"name": "张三", "resume_summary": "3年Python经验"}
    store.save_profile("c1", profile)
    loaded = store.load_profile("c1")
    assert loaded["name"] == "张三"
    assert loaded["resume_summary"] == "3年Python经验"

def test_load_profile_returns_empty_for_new_candidate(tmp_path):
    store = SessionStore(root=tmp_path)
    assert store.load_profile("c1") == {}
```

- [ ] **Step 1.2: Run tests to verify they fail**

```bash
cd D:/CC && python -m pytest tests/test_session_store.py::test_state_has_conversation_and_profile_defaults tests/test_session_store.py::test_load_state_loads_memory_into_conversation tests/test_session_store.py::test_load_and_save_profile tests/test_session_store.py::test_load_profile_returns_empty_for_new_candidate -v
```

Expected: FAIL with `AttributeError: 'SessionState' object has no attribute 'conversation'`

- [ ] **Step 1.3: 实现 SessionState 扩展 + SessionStore profile 方法**

Edit `src/runtime/session_store.py` — add fields to `SessionState`:

```python
from datetime import datetime, timezone

@dataclass
class SessionState:
    candidate_id: str
    current_stage: str = DEFAULT_STAGE
    scores: dict = field(default_factory=dict)
    records: dict = field(default_factory=dict)
    resume: dict = field(default_factory=dict)
    pending: str = ""
    conversation: list = field(default_factory=list)    # L3 对话内存缓存
    profile: dict = field(default_factory=dict)         # L2 候选人档案
    compaction: dict = field(default_factory=lambda: {"summary": "", "offset": 0})
    updated_at: str = ""
```

Update `load_state()` to load memory.jsonl and profile.json:

```python
def load_state(self, cid: str) -> SessionState:
    p = self._dir(cid) / "state.json"
    if not p.exists():
        state = SessionState(candidate_id=cid)
    else:
        with open(p, "r", encoding="utf-8") as f:
            state = SessionState(**json.load(f))
    # L3: Load conversation from memory.jsonl on first access
    state.conversation = self.read_memory(cid)
    # L2: Load profile
    state.profile = self.load_profile(cid)
    return state
```

Add `load_profile()` and `save_profile()` methods:

```python
def load_profile(self, cid: str) -> dict:
    p = self._dir(cid) / "profile.json"
    if not p.exists():
        return {}
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)

def save_profile(self, cid: str, profile: dict) -> None:
    d = self._dir(cid)
    tmp = d / "profile.json.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(profile, f, ensure_ascii=False, indent=2)
    os.replace(tmp, d / "profile.json")
```

Also add `import os` at top if not already present (it is).

- [ ] **Step 1.4: Run tests to verify they pass**

```bash
cd D:/CC && python -m pytest tests/test_session_store.py -v
```

Expected: 8 PASS (4 existing + 4 new)

- [ ] **Step 1.5: Commit**

```bash
cd D:/CC && git add src/runtime/session_store.py tests/test_session_store.py
git commit -m "feat: SessionState adds conversation/profile, SessionStore loads memory.jsonl + profile.json"
```

---

### Task 2: 对话持久化 — memory.jsonl 激活

**Files:**
- Modify: `src/web/server.py:88-106`
- Modify: `src/tools/communication.py`

- [ ] **Step 2.1: 添加对话写入测试**

Add to `tests/test_session_store.py`:

```python
import json
from datetime import datetime, timezone

def test_memory_entry_has_stage_field(tmp_path):
    store = SessionStore(root=tmp_path)
    ts = datetime.now(timezone.utc).isoformat()
    store.append_memory("c1", {"role": "candidate", "content": "你好", "stage": "screen", "ts": ts})
    rows = store.read_memory("c1")
    assert rows[0]["stage"] == "screen"
    assert "ts" in rows[0]
```

- [ ] **Step 2.2: Run test to verify it passes**

```bash
cd D:/CC && python -m pytest tests/test_session_store.py::test_memory_entry_has_stage_field -v
```

Expected: PASS (append_memory already works, just verifying format)

- [ ] **Step 2.3: 修改 handler — 写入 memory.jsonl**

Edit `src/web/server.py:88-107` — replace the handler's candidate_msg branch:

```python
async def handler(state, _event):
    new_state, result = await _get_agent().turn(state, _event)
    ts = datetime.now(timezone.utc).isoformat()

    # L3: Persist conversation to memory.jsonl
    stage = new_state.current_stage
    store = _get_sessions()._store
    if _event.type == "candidate_msg":
        text = (_event.payload or {}).get("text", "")
        if text:
            entry = {"role": "candidate", "content": text, "stage": stage, "ts": ts}
            new_state.conversation.append(entry)
            store.append_memory(state.candidate_id, entry)

    # Record Agent sent messages from tool_calls
    tcs = result.get("tool_calls", [])
    for tc in tcs:
        name = tc.get("name") if isinstance(tc, dict) else tc
        if name == "send_message":
            args = tc.get("arguments", {}) if isinstance(tc, dict) else {}
            content = args.get("content", "")
            if content:
                entry = {"role": "hr", "content": content, "stage": stage, "ts": ts}
                new_state.conversation.append(entry)
                store.append_memory(state.candidate_id, entry)

    _captured["data"] = result
    return new_state
```

Also add imports at top of server.py:
```python
from datetime import datetime, timezone
```

And remove the old `store = get_store()` and `send_message` calls from the handler.

- [ ] **Step 2.4: 简化 send_message 工具**

Edit `src/tools/communication.py`:

```python
@tool(name="send_message", description="发送消息给候选人", tags=["comm", "write"])
async def send_message(candidate_id: str, content: str) -> ToolResult:
    # Handler persists the message to memory.jsonl. Tool only returns status.
    return ToolResult.ok({"candidate_id": candidate_id, "sent": True},
                         summary=f"message sent ({len(content)} chars)")
```

Remove `from tools.datastore import get_store` import if no longer used.

- [ ] **Step 2.5: 更新 conversation API**

Edit `src/web/server.py:173-178` — the conversation endpoint now reads from SessionStore:

```python
@app.get("/api/candidates/{cid}/conversation")
async def get_conversation(cid: str):
    """Return the candidate's chat conversation history."""
    store = _get_sessions()._store
    msgs = store.read_memory(cid)
    return {"candidate_id": cid, "messages": msgs}
```

- [ ] **Step 2.6: Run web + tool tests**

```bash
cd D:/CC && python -m pytest tests/test_web_v3.py tests/test_send_tools.py tests/test_tool_registry.py -v -m "not slow"
```

Expected: all PASS

- [ ] **Step 2.7: Commit**

```bash
cd D:/CC && git add src/web/server.py src/tools/communication.py tests/test_session_store.py
git commit -m "feat: activate memory.jsonl — handler persists conversation, tool simplified"
```

---

### Task 3: agent.py 上下文重构

**Files:**
- Modify: `src/runtime/agent.py:33-55`

- [ ] **Step 3.1: 重写 agent.py 上下文构建**

Edit `src/runtime/agent.py` — replace the candidate info + conversation section:

```python
    async def turn(self, state, event: Event):
        skill = self.skills.for_stage(state.current_stage)

        turn_tools = list(skill.allowed_tools)
        if event.type == "hr_decision":
            turn_tools = turn_tools + SEND_TOOLS

        # L2: Ensure profile has candidate name (from CandidateStore)
        from tools.datastore import get_store
        store = get_store()
        if not state.profile.get("name"):
            cinfo = store.get_candidate(state.candidate_id)
            state.profile["name"] = cinfo.get("name", "")

        # L3: Build conversation text from state.conversation, grouped by stage
        conv_lines = []
        for m in state.conversation[-20:]:  # last 20 entries
            role = "候选人" if m.get("role") == "candidate" else "HR"
            stage = m.get("stage", "")
            conv_lines.append(f"[{stage}] {role}: {m.get('content', '')}")
        conv_text = "\n".join(conv_lines)

        ctx = {
            "stage": state.current_stage,
            "event": {"type": event.type, "payload": event.payload or {}},
            "scores": state.scores,
            "resume_summary": state.profile.get("resume_summary", ""),
            "candidate_info": {
                "name": state.profile.get("name", ""),
                "current_stage": state.current_stage,
            },
            "conversation": conv_text,
            "refs": self.skills.shared_references(),
        }
```

- [ ] **Step 3.2: 运行测试**

```bash
cd D:/CC && python -m pytest tests/test_events_human_gate.py tests/test_e2e_v3.py -v -m "not slow"
```

Expected: all PASS (tests use FakeReg/FakeTools, don't depend on CandidateStore conversations)

- [ ] **Step 3.3: Commit**

```bash
cd D:/CC && git add src/runtime/agent.py
git commit -m "feat: agent.py ctx reads from state.conversation + state.profile"
```

---

### Task 4: CandidateStore 清理

**Files:**
- Modify: `src/tools/datastore.py`
- Modify: `tests/test_datastore.py`

- [ ] **Step 4.1: 移除 CandidateStore 对话方法**

Edit `src/tools/datastore.py` — remove these methods and fields:
- `_conversations` dict (line ~52)
- `send_message()` (line ~103)
- `record_outbound()` (line ~111)
- `_generate_reply()` (line ~116)
- `_append_msg()` (line ~133)
- `get_conversation()` (line ~141)

Keep: `_candidates`, `_jds`, `_stages`, `_records`, `_scores`, `_reports`

Also remove `import time, import random` if no longer used.

- [ ] **Step 4.2: 更新 test_datastore.py**

Remove these test functions from `tests/test_datastore.py`:
- `test_store_send_message_adds_to_conversation`
- `test_store_send_message_auto_reply_for_resume`

Keep: `test_store_loads_resumes`, `test_store_get_resume`, `test_store_has_resume`, `test_store_list_candidates`, `test_store_list_jds`

- [ ] **Step 4.3: 运行测试**

```bash
cd D:/CC && python -m pytest tests/test_datastore.py -v
```

Expected: 5 PASS (2 removed)

- [ ] **Step 4.4: 检查其他测试是否受影响**

```bash
cd D:/CC && python -m pytest tests/test_e2e_v3.py tests/test_agent_loop.py -v -m "not slow"
```

Expected: all PASS

- [ ] **Step 4.5: Commit**

```bash
cd D:/CC && git add src/tools/datastore.py tests/test_datastore.py
git commit -m "refactor: remove conversation storage from CandidateStore"
```

---

### Task 5: 全量验证与清理

- [ ] **Step 5.1: Run full test suite**

```bash
cd D:/CC && python -m pytest -m "not slow and not requires_api_key" -q
```

Expected: all tests PASS

- [ ] **Step 5.2: Clean sessions and restart server**

```bash
rm -rf D:/CC/sessions/*
cd D:/CC/src && python -m web.server
```

- [ ] **Step 5.3: Manual smoke test**

1. Open `http://localhost:8080` → select resume_01 → send "你好"
2. Check `sessions/resume_01/memory.jsonl` exists with conversation entries
3. Check `sessions/resume_01/profile.json` has candidate name
4. Restart server → select resume_01 again → conversation should restore from files

- [ ] **Step 5.4: Final commit**

```bash
git add -A && git commit -m "chore: full test verification, clean sessions"
```
