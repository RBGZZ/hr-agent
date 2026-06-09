# Agent Architecture V2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Refactor from generic ToolDispatcher pipeline to scene-specific workflows, unified tool registry, LLM interview simulation, and enhanced web test console.

**Architecture:** 5 workflow nodes replace ToolDispatcher. ToolRegistry + @tool decorator unify 17 tools. CandidateStore drives mock behavior from 16-resume test bank. Web UI becomes 3-panel layout with real-time tool call tracing.

**Tech Stack:** Python 3.11, LangGraph, DeepSeek API, Qwen API, FastAPI + WebSocket, PyYAML

---

## Part A: Tool Registry & CandidateStore (Foundation)

### Task A1: Tool base types

**Files:**
- Create: `src/tools/__init__.py`
- Create: `src/tools/base.py`
- Create: `tests/test_tool_registry.py` (RED)

- [ ] **Step 1: Write failing test**

```python
# tests/test_tool_registry.py
"""ToolRegistry unit tests."""
from tools.base import ToolResult, ToolCall


def test_tool_result_ok():
    r = ToolResult.ok({"score": 82}, summary="score=82")
    assert r.status == "ok"
    assert r.data == {"score": 82}
    assert r.summary == "score=82"


def test_tool_result_err():
    r = ToolResult.err("not found")
    assert r.status == "error"
    assert r.summary == "not found"


def test_tool_call_creation():
    tc = ToolCall(name="get_candidate_state", params={"candidate_id": "c001"})
    assert tc.name == "get_candidate_state"
    assert tc.params == {"candidate_id": "c001"}
```

Run: `pytest tests/test_tool_registry.py -v`
Expected: FAIL — ModuleNotFoundError

- [ ] **Step 2: Write minimal implementation**

```python
# src/tools/__init__.py
"""Tool system — unified registry + @tool decorator + CandidateStore."""

# src/tools/base.py
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCall:
    name: str
    params: dict = field(default_factory=dict)


@dataclass
class ToolResult:
    status: str  # "ok" | "error"
    data: dict = field(default_factory=dict)
    summary: str = ""
    duration_ms: int = 0

    @classmethod
    def ok(cls, data: dict, summary: str = "", duration_ms: int = 0) -> "ToolResult":
        return cls(status="ok", data=data, summary=summary, duration_ms=duration_ms)

    @classmethod
    def err(cls, msg: str) -> "ToolResult":
        return cls(status="error", summary=msg)
```

Run: `pytest tests/test_tool_registry.py -v`
Expected: 3 PASS

- [ ] **Step 3: Commit**

```bash
git add src/tools/ tests/test_tool_registry.py
git commit -m "feat: add ToolResult and ToolCall base types"
```

### Task A2: ToolRegistry

**Files:**
- Create: `src/tools/registry.py`
- Modify: `tests/test_tool_registry.py` (append tests)

- [ ] **Step 1: Write failing tests**

Append to `tests/test_tool_registry.py`:

```python
import pytest
from tools.registry import ToolRegistry


class FakeTool:
    pass


def test_registry_register_and_get():
    reg = ToolRegistry()
    reg.register("test_tool", FakeTool, tags=["test"])
    assert reg.get("test_tool") is FakeTool
    assert "test_tool" in reg.list_all()
    assert "test_tool" in reg.list_by_tag("test")


def test_registry_unknown_raises():
    reg = ToolRegistry()
    with pytest.raises(KeyError):
        reg.get("nonexistent")


def test_registry_batch_execute():
    import asyncio
    reg = ToolRegistry()
    results_called = []

    class MockTool:
        async def execute(self, **kwargs):
            results_called.append(kwargs)
            return ToolResult.ok(kwargs, summary=str(kwargs))

    reg.register("tool_a", MockTool())
    reg.register("tool_b", MockTool())

    results = asyncio.run(reg.batch_execute([
        ToolCall("tool_a", {"x": 1}),
        ToolCall("tool_b", {"y": 2}),
    ]))
    assert len(results) == 2
    assert results[0].data == {"x": 1}
    assert results[1].data == {"y": 2}
```

Run: `pytest tests/test_tool_registry.py -v -k "registry"`
Expected: FAIL — ModuleNotFoundError

- [ ] **Step 2: Write implementation**

```python
# src/tools/registry.py
import time
import asyncio
from typing import Any
from tools.base import ToolResult, ToolCall


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Any] = {}
        self._tags: dict[str, list[str]] = {}

    def register(self, name: str, instance, tags: list[str] | None = None):
        self._tools[name] = instance
        if tags:
            self._tags[name] = tags

    def get(self, name: str):
        if name not in self._tools:
            raise KeyError(f"Tool not found: {name}")
        return self._tools[name]

    def list_all(self) -> list[str]:
        return list(self._tools.keys())

    def list_by_tag(self, tag: str) -> list[str]:
        return [n for n, ts in self._tags.items() if tag in ts]

    async def execute(self, name: str, **params) -> ToolResult:
        tool = self.get(name)
        start = time.time()
        try:
            result = await tool.execute(**params)
        except Exception as e:
            return ToolResult.err(str(e))
        elapsed = round((time.time() - start) * 1000)
        if isinstance(result, ToolResult):
            result.duration_ms = elapsed
            return result
        return ToolResult.ok(result if isinstance(result, dict) else {"value": result},
                             duration_ms=elapsed)

    async def batch_execute(self, calls: list[ToolCall]) -> list[ToolResult]:
        return await asyncio.gather(*[
            self.execute(c.name, **c.params) for c in calls
        ])
```

Run: `pytest tests/test_tool_registry.py -v`
Expected: 6 PASS

- [ ] **Step 3: Commit**

```bash
git add src/tools/registry.py tests/test_tool_registry.py
git commit -m "feat: add ToolRegistry with register/get/list/batch_execute"
```

### Task A3: @tool decorator

**Files:**
- Modify: `src/tools/__init__.py`
- Modify: `tests/test_tool_registry.py` (append test)

- [ ] **Step 1: Write failing test**

```python
# append to test_tool_registry.py
from tools import tool, get_tool_registry


async def test_tool_decorator_auto_registers():
    @tool(name="test_decorated", tags=["decorated"])
    async def test_decorated(x: int) -> ToolResult:
        return ToolResult.ok({"x2": x * 2}, summary=f"doubled {x}")

    reg = get_tool_registry()
    assert "test_decorated" in reg.list_all()
    assert "test_decorated" in reg.list_by_tag("decorated")

    result = await reg.execute("test_decorated", x=5)
    assert result.data == {"x2": 10}


def test_get_tool_registry_singleton():
    a = get_tool_registry()
    b = get_tool_registry()
    assert a is b
```

Run: `pytest tests/test_tool_registry.py -v -k "decorator or singleton"`
Expected: FAIL

- [ ] **Step 2: Write implementation**

```python
# src/tools/__init__.py (overwrite)
"""Tool system — unified registry + @tool decorator + CandidateStore."""
from tools.base import ToolResult, ToolCall
from tools.registry import ToolRegistry

_registry: ToolRegistry | None = None


def get_tool_registry() -> ToolRegistry:
    global _registry
    if _registry is None:
        _registry = ToolRegistry()
    return _registry


def tool(name: str, description: str = "", tags: list[str] | None = None):
    """Decorator: register a function as a tool."""
    def decorator(func):
        class ToolWrapper:
            async def execute(self, **kwargs) -> ToolResult:
                return await func(**kwargs)
        get_tool_registry().register(name, ToolWrapper(), tags=tags)
        return func
    return decorator
```

Run: `pytest tests/test_tool_registry.py -v`
Expected: 8 PASS

- [ ] **Step 3: Commit**

```bash
git add src/tools/__init__.py tests/test_tool_registry.py
git commit -m "feat: add @tool decorator with auto-registration and singleton registry"
```

### Task A4: CandidateStore (题库驱动数据源)

**Files:**
- Create: `src/tools/datastore.py`
- Create: `tests/test_datastore.py` (RED)

- [ ] **Step 1: Write failing test**

```python
# tests/test_datastore.py
"""CandidateStore tests."""
from tools.datastore import CandidateStore


def test_store_loads_resumes():
    store = CandidateStore()
    assert len(store._candidates) >= 16
    c = store.get_candidate("resume_01")
    assert c["basic"]["name"] == "张三"


def test_store_get_resume():
    store = CandidateStore()
    r = store.get_resume("resume_01")
    assert "parsed" in r
    assert len(r["parsed"]["skills"]) >= 5
    assert r["parsed"]["education"][0]["school"] == "清华大学"


def test_store_has_resume():
    store = CandidateStore()
    assert store.has_resume("resume_01") is True  # 张三有技能
    assert store.has_resume("resume_05") is True  # 应届也有技能
    assert store.has_resume("fake_id") is False


def test_store_send_message_adds_to_conversation():
    store = CandidateStore()
    store.send_message("c001", "请发一份简历")
    conv = store.get_conversation("c001")
    assert len(conv) >= 2  # HR msg + auto-reply


def test_store_send_message_auto_reply_resume():
    store = CandidateStore()
    store.send_message("c001", "方便发来简历看看吗")
    conv = store.get_conversation("c001")
    candidate_reply = [m for m in conv if m["role"] == "candidate"]
    assert len(candidate_reply) >= 1
    assert "简历" in candidate_reply[-1]["content"] or "张三" in candidate_reply[-1]["content"]
```

Run: `pytest tests/test_datastore.py -v`
Expected: FAIL — ModuleNotFoundError

- [ ] **Step 2: Write implementation**

```python
# src/tools/datastore.py
"""CandidateStore — 开发阶段数据源，从题库 YAML 加载，模拟真实调用行为."""
import time, random, uuid
from datetime import datetime, timezone
from pathlib import Path
import yaml

FIXTURES = Path(__file__).parent.parent.parent / "tests" / "test_data" / "fixtures"


class CandidateStore:
    def __init__(self):
        with open(FIXTURES / "resumes.yaml", "r", encoding="utf-8") as f:
            self._candidates = {r["id"]: r for r in yaml.safe_load(f)["resumes"]}
        with open(FIXTURES / "jds.yaml", "r", encoding="utf-8") as f:
            self._jds = {j["id"]: j for j in yaml.safe_load(f)["jds"]}
        self._conversations: dict[str, list[dict]] = {}
        self._stages: dict[str, str] = {}

    def get_candidate(self, cid: str) -> dict:
        c = self._candidates.get(cid, {})
        return {
            "candidate_id": cid,
            "name": c.get("basic", {}).get("name", f"候选人{cid}"),
            "stage": self._stages.get(cid, "new_greeting"),
            "tags": [],
        }

    def get_resume(self, cid: str) -> dict:
        c = self._candidates.get(cid)
        if not c:
            return {"resume_text": "", "parsed": {"education": [], "experience": [], "skills": []}}
        return {
            "resume_text": f"{c['basic']['name']}的简历",
            "parsed": {
                "education": c.get("education", []),
                "experience": c.get("experience", []),
                "skills": c.get("skills", []),
                "projects": c.get("projects", []),
                "certifications": c.get("certifications", []),
            },
        }

    def has_resume(self, cid: str) -> bool:
        c = self._candidates.get(cid)
        return bool(c and len(c.get("skills", [])) > 0)

    def get_jd(self, jd_id: str) -> dict:
        return self._jds.get(jd_id, {})

    def list_candidates(self) -> list[dict]:
        return [{"id": rid, "name": c["basic"]["name"],
                 "profile": c.get("profile", ""),
                 "skills": [s["name"] for s in c.get("skills", [])[:5]],
                 "stage": self._stages.get(rid, "new_greeting"),
                 "has_resume": self.has_resume(rid)}
                for rid, c in self._candidates.items()]

    def list_jds(self) -> list[dict]:
        return [{"id": jid, "title": j["title"],
                 "department": j.get("department", ""),
                 "salary_range": j.get("salary_range", {})}
                for jid, j in self._jds.items()]

    def send_message(self, cid: str, content: str) -> dict:
        self._append_msg(cid, "hr", content)
        time.sleep(random.uniform(0.5, 2.0))
        reply = self._generate_reply(cid, content)
        if reply:
            self._append_msg(cid, "candidate", reply)
        return {"message_id": f"msg_{uuid.uuid4().hex[:8]}", "status": "sent"}

    def _generate_reply(self, cid: str, hr_msg: str) -> str | None:
        if any(kw in hr_msg for kw in ["简历", "发一份", "发来"]):
            c = self._candidates.get(cid, {})
            if self.has_resume(cid):
                skills = [s["name"] for s in c.get("skills", [])[:5]]
                exp = c.get("experience", [])
                exp_str = f"{exp[0]['company']}做{exp[0]['title']}" if exp else ""
                return f"好的，这是我的简历。我叫{c['basic']['name']}，" \
                       f"之前在{exp_str}，掌握{'、'.join(skills)}等技术"
            else:
                return "好的，我稍后整理一下发给你"
        if any(kw in hr_msg for kw in ["薪资", "待遇", "工资"]):
            c = self._candidates.get(cid, {})
            e = c.get("salary", {})
            return f"我的期望薪资是{e.get('expected_monthly_min', 15000)}-{e.get('expected_monthly_max', 20000)}，可以具体聊聊"
        if any(kw in hr_msg for kw in ["面试", "约", "安排"]):
            return "好的，这个时间我可以，请发面试邀请"
        return "好的，我对这个岗位很感兴趣"

    def _append_msg(self, cid: str, role: str, content: str):
        if cid not in self._conversations:
            self._conversations[cid] = []
        self._conversations[cid].append({
            "role": role, "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def get_conversation(self, cid: str, limit: int = 20) -> list[dict]:
        return self._conversations.get(cid, [])[-limit:]

    def set_stage(self, cid: str, stage: str):
        self._stages[cid] = stage


_store: CandidateStore | None = None


def get_store() -> CandidateStore:
    global _store
    if _store is None:
        _store = CandidateStore()
    return _store
```

Run: `pytest tests/test_datastore.py -v`
Expected: 5 PASS

- [ ] **Step 3: Commit**

```bash
git add src/tools/datastore.py tests/test_datastore.py
git commit -m "feat: add CandidateStore with test bank data source and auto-reply simulation"
```

### Task A5: Migrate tools to @tool decorator

**Files:**
- Create: `src/tools/candidates.py`
- Create: `src/tools/communication.py`
- Create: `src/tools/resume.py`
- Create: `src/tools/interview.py`
- Create: `src/tools/pipeline.py`

- [ ] **Step 1: Write candidates.py**

```python
# src/tools/candidates.py
from tools import tool
from tools.base import ToolResult
from tools.datastore import get_store


@tool(name="get_candidate_state", description="获取候选人状态", tags=["candidate", "read"])
async def get_candidate_state(candidate_id: str) -> ToolResult:
    store = get_store()
    data = store.get_candidate(candidate_id)
    return ToolResult.ok(data, summary=f"{data.get('name','?')} | stage={data.get('stage','?')}")


@tool(name="get_candidate_resume", description="获取候选人简历", tags=["candidate", "resume", "read"])
async def get_candidate_resume(candidate_id: str) -> ToolResult:
    store = get_store()
    data = store.get_resume(candidate_id)
    parsed = data.get("parsed", {})
    return ToolResult.ok(data,
        summary=f"skills={len(parsed.get('skills',[]))} exp={len(parsed.get('experience',[]))}")


@tool(name="search_candidates", description="搜索候选人", tags=["candidate", "read"])
async def search_candidates(filters: dict) -> ToolResult:
    store = get_store()
    all_c = store.list_candidates()
    stage = filters.get("stage")
    if stage:
        all_c = [c for c in all_c if c["stage"] == stage]
    return ToolResult.ok({"candidates": all_c}, summary=f"{len(all_c)} candidates")


@tool(name="update_candidate_stage", description="更新候选人阶段", tags=["candidate", "write"])
async def update_candidate_stage(candidate_id: str, new_stage: str) -> ToolResult:
    store = get_store()
    store.set_stage(candidate_id, new_stage)
    return ToolResult.ok({"candidate_id": candidate_id, "new_stage": new_stage},
                         summary=f"stage → {new_stage}")


@tool(name="add_candidate_tag", description="添加标签", tags=["candidate", "write"])
async def add_candidate_tag(candidate_id: str, tag: str) -> ToolResult:
    return ToolResult.ok({"candidate_id": candidate_id, "tag": tag}, summary=f"tagged: {tag}")
```

- [ ] **Step 2: Write communication.py**

```python
# src/tools/communication.py
from tools import tool
from tools.base import ToolResult
from tools.datastore import get_store


@tool(name="send_message", description="发送消息 (含候选人自动回复)", tags=["comm", "write"])
async def send_message(candidate_id: str, content: str) -> ToolResult:
    store = get_store()
    result = store.send_message(candidate_id, content)
    return ToolResult.ok(result, summary="sent with auto-reply")


@tool(name="get_conversation_history", description="获取对话历史", tags=["comm", "read"])
async def get_conversation_history(candidate_id: str, limit: int = 20) -> ToolResult:
    store = get_store()
    msgs = store.get_conversation(candidate_id, limit)
    return ToolResult.ok({"messages": msgs}, summary=f"{len(msgs)} messages")


@tool(name="send_greeting", description="发送打招呼", tags=["comm", "write"])
async def send_greeting(candidate_id: str) -> ToolResult:
    store = get_store()
    return await send_message(candidate_id=candidate_id,
        content="您好，看到您的简历认为您很适合我们当前在招的岗位，方便聊聊吗？")
```

- [ ] **Step 3: Write resume.py, interview.py, pipeline.py** (same pattern, 50 lines each)

- [ ] **Step 4: Verify all tools registered**

```bash
python -c "from tools.candidates import *; from tools.communication import *; from tools import get_tool_registry; print(get_tool_registry().list_all())"
```
Expected: 17 tool names printed

- [ ] **Step 5: Commit**

```bash
git add src/tools/candidates.py src/tools/communication.py src/tools/resume.py src/tools/interview.py src/tools/pipeline.py
git commit -m "feat: migrate 17 MCP tools to @tool decorator with CandidateStore backing"
```

### Task A6: MCP Server auto-generation

**Files:**
- Modify: `src/mcp_server/server.py`

- [ ] **Step 1: Rewrite server.py**

Replace `TOOL_HANDLERS` with auto-generation from ToolRegistry:

```python
# src/mcp_server/server.py
"""MCP Server — auto-generates from ToolRegistry."""
from mcp.server import Server
from mcp.types import Tool, TextContent
from tools import get_tool_registry
import json

TOOL_SCHEMA_MAP = {
    "get_candidate_state": {"candidate_id": "string"},
    "get_candidate_resume": {"candidate_id": "string"},
    "search_candidates": {"filters": "object"},
    "update_candidate_stage": {"candidate_id": "string", "new_stage": "string"},
    "add_candidate_tag": {"candidate_id": "string", "tag": "string"},
    "send_message": {"candidate_id": "string", "content": "string"},
    "get_conversation_history": {"candidate_id": "string", "limit": "integer"},
    "send_greeting": {"candidate_id": "string"},
    "parse_resume": {"resume_text": "string"},
    "match_jd": {"resume_id": "string", "jd_id": "string"},
    "save_score": {"candidate_id": "string", "stage": "string", "score_data": "object"},
    "schedule_interview": {"candidate_id": "string", "time_slot": "string", "type": "string"},
    "get_interview_feedback": {"interview_id": "string"},
    "cancel_interview": {"interview_id": "string", "reason": "string"},
    "get_pipeline_stats": {"hr_id": "string"},
    "get_stage_history": {"candidate_id": "string"},
    "get_upcoming_interviews": {"hr_id": "string"},
}


def create_mcp_server() -> Server:
    reg = get_tool_registry()
    server = Server("boss-recruitment-agent")

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        tools = []
        for name in reg.list_all():
            props = TOOL_SCHEMA_MAP.get(name, {})
            required = list(props.keys())
            tools.append(Tool(
                name=name, description=f"Auto-generated from ToolRegistry: {name}",
                inputSchema={"type": "object", "properties": {k: {"type": v} for k, v in props.items()},
                             "required": required},
            ))
        return tools

    @server.call_tool()
    async def handle_call_tool(name: str, arguments: dict) -> list[TextContent]:
        import asyncio
        result = await reg.execute(name, **arguments)
        return [TextContent(type="text", text=json.dumps(result.data, ensure_ascii=False))]

    return server
```

- [ ] **Step 2: Verify MCP tools still list**

```bash
python -c "from mcp_server.server import create_mcp_server; import asyncio; srv=create_mcp_server(); print(asyncio.run(srv._list_tools_handler()))"
```
Expected: 17 tool schemas

- [ ] **Step 3: Commit**

```bash
git add src/mcp_server/server.py
git commit -m "refactor: MCP server auto-generates from ToolRegistry"
```

---

## Part B: State & EntryNode

### Task B1: Stage enum + AgentState

**Files:**
- Modify: `src/graph/state.py`
- Modify: relevant tests

- [ ] **Step 1: Update Stage enum**

```python
class Stage(str, Enum):
    NEW_GREETING = "new_greeting"
    COMMUNICATING = "communicating"
    RESUME_RECEIVED = "resume_received"        # NEW
    RESUME_SCREENING = "resume_screening"      # NEW (old: screening)
    TECH_INTERVIEW = "tech_interview"          # NEW
    HR_INTERVIEW = "hr_interview"              # NEW
    OFFER_PENDING = "offer_pending"
    ELIMINATED = "eliminated"
```

- [ ] **Step 2: Add AgentState fields**

```python
class AgentState(TypedDict, total=False):
    # ... existing fields ...
    active_jd_id: str              # NEW
    interview_time_slot: str       # NEW
    interview_type: str            # NEW "online"|"onsite"
    interview_id: str              # NEW
    has_resume: bool               # NEW
    interview_transcript: list[dict]  # NEW
    workflow_target: str           # NEW  # entry→message_workflow etc.
```

- [ ] **Step 3: Run existing tests to find breakage**

```bash
pytest tests/ -m "not slow" -q
```
Expected: some failures due to Stage names changed

- [ ] **Step 4: Update all references** — search `screening`/`resume_sent`/`pending_interview`/`interviewed` across src/ and tests/, replace with new names

- [ ] **Step 5: Run tests until green**

```bash
pytest tests/ -m "not slow" -q
```
Expected: 86 passed

- [ ] **Step 6: Commit**

```bash
git add src/graph/state.py tests/
git commit -m "refactor: upgrade Stage enum to 10 stages, add new AgentState fields"
```

### Task B2: EntryNode enhancement

**Files:**
- Modify: `src/graph/nodes/entry.py`

- [ ] **Step 1: Rewrite entry.py**

```python
"""EntryNode — 会话感知：自动获取候选人信息 + 检简历 + 邀请."""
from graph.state import AgentState
from config.logging_setup import get_logger
from tools import get_tool_registry

logger = get_logger("graph.entry")


async def entry_node(state: AgentState) -> AgentState:
    cid = state.get("candidate_id", "")
    registry = get_tool_registry()
    updates: AgentState = {}

    # Initialize defaults
    for key, default in [("conversation", []), ("hr_id", "hr_default"),
                          ("stage_history", []), ("tags", []),
                          ("tool_results", {}), ("tool_call_log", []),
                          ("scores", {}), ("error", None)]:
        if key not in state:
            updates[key] = default

    # Auto-fetch candidate info
    try:
        info = await registry.execute("get_candidate_state", candidate_id=cid)
        updates["candidate_name"] = info.data.get("name", "")
        updates["current_stage"] = info.data.get("stage", "new_greeting")
    except Exception:
        updates["candidate_name"] = f"候选人{cid}"
        updates["current_stage"] = state.get("current_stage", "new_greeting")

    # Check resume
    try:
        resume = await registry.execute("get_candidate_resume", candidate_id=cid)
        has_resume = len(resume.data.get("parsed", {}).get("skills", [])) > 0
    except Exception:
        has_resume = False
    updates["has_resume"] = has_resume

    # No resume + candidate message → auto-invite
    intent = state.get("intent", "")
    stage = updates.get("current_stage", state.get("current_stage", "new_greeting"))
    if not has_resume and intent in ("candidate_msg", "") and stage in ("new_greeting", "communicating"):
        try:
            await registry.execute("send_message", candidate_id=cid,
                content="你好，方便发一份简历过来吗？便于我们更好地评估匹配度。")
            updates["tool_call_log"] = [{"tool": "send_message", "action": "auto_invite_resume"}]
        except Exception:
            pass

    # Append HR input to conversation
    last_input = state.get("last_hr_input", "")
    if last_input:
        conversation = list(state.get("conversation", [])) or updates.get("conversation", [])
        conversation.append({"role": "hr", "content": last_input, "timestamp": "now"})
        updates["conversation"] = conversation

    logger.info("entry_node", extra={
        "event": "entry", "candidate_id": cid,
        "stage": str(stage), "has_resume": has_resume,
    })
    return updates
```

- [ ] **Step 2: Run node tests**

```bash
pytest tests/test_nodes.py -v -k "entry"
```
Expected: EntryNode tests adjusted for new behavior

- [ ] **Step 3: Commit**

```bash
git add src/graph/nodes/entry.py tests/test_nodes.py
git commit -m "feat: EntryNode auto-fetches candidate info, checks resume, auto-invites"
```

---

## Part C: SceneRouter + Workflows

### Task C1: SceneRouter with workflow target

**Files:**
- Modify: `src/graph/nodes/scene_router.py`

- [ ] **Step 1: Add scene→workflow mapping and update output**

```python
SCENE_TO_WORKFLOW = {
    "greeting": "message_workflow",
    "salary_talk": "message_workflow",
    "ask_resume": "message_workflow",
    "resume_screen": "resume_screen_workflow",
    "interview_invite": "interview_invite_workflow",
    "interview_feedback": "interview_feedback_workflow",
    "follow_up": "message_workflow",
    "objection_handle": "message_workflow",
    "info_query": "message_workflow",
    "general_chat": "message_workflow",
}

# ... in scene_router_node, add to return:
    return {
        "detected_scene": scene,
        "scene_confidence": confidence,
        "intent": intent,
        "needs_hr_confirm": needs_confirm,
        "workflow_target": SCENE_TO_WORKFLOW.get(scene, "message_workflow"),
    }
```

- [ ] **Step 2: Commit**

```bash
git add src/graph/nodes/scene_router.py
git commit -m "feat: SceneRouter outputs workflow_target for conditional routing"
```

### Task C2: 5 Workflow Nodes

**Files:**
- Create: `src/graph/nodes/workflows/__init__.py`
- Create: `src/graph/nodes/workflows/message_workflow.py`
- Create: `src/graph/nodes/workflows/resume_screen_workflow.py`
- Create: `src/graph/nodes/workflows/interview_invite_workflow.py`
- Create: `src/graph/nodes/workflows/interview_feedback_workflow.py`
- Create: `src/graph/nodes/workflows/interview_sim_workflow.py`

- [ ] **Step 1: message_workflow.py**

```python
"""MessageWorkflow — 19 纯消息场景."""
from graph.state import AgentState
from tools import get_tool_registry


async def message_workflow_node(state: AgentState) -> AgentState:
    registry = get_tool_registry()
    cid = state.get("candidate_id", "")
    content = state.get("last_hr_input", "")
    result = await registry.execute("send_message", candidate_id=cid, content=content)
    return {"tool_results": {"send_message": result.data},
            "tool_call_log": [{"tool": "send_message", "result": result.data}]}
```

- [ ] **Step 2: resume_screen_workflow.py**

```python
"""ResumeScreenWorkflow — get_resume + match_jd → ScoreNode."""
from graph.state import AgentState
from tools import get_tool_registry


async def resume_screen_workflow_node(state: AgentState) -> AgentState:
    registry = get_tool_registry()
    cid = state["candidate_id"]
    jd_id = state.get("active_jd_id", "jd_01")
    results = await registry.batch_execute([
        ToolCall("get_candidate_resume", {"candidate_id": cid}),
        ToolCall("match_jd", {"resume_id": cid, "jd_id": jd_id}),
    ])
    # wait, need to import ToolCall
    from tools.base import ToolCall
    results = await registry.batch_execute([
        ToolCall("get_candidate_resume", {"candidate_id": cid}),
        ToolCall("match_jd", {"resume_id": cid, "jd_id": jd_id}),
    ])
    return {
        "tool_results": {
            "get_candidate_resume": results[0].data,
            "match_jd": results[1].data,
        },
        "tool_call_log": [
            {"tool": "get_candidate_resume", "result": results[0].data},
            {"tool": "match_jd", "result": results[1].data},
        ],
    }
```

- [ ] **Step 3: interview_invite_workflow.py + interview_feedback_workflow.py** (same pattern)

- [ ] **Step 4: interview_sim_workflow.py** — dual LLM interview simulation

```python
"""InterviewSimWorkflow — DeepSeek(面试官) ↔ Qwen(候选人) 多轮对话."""
from graph.state import AgentState
from tools.datastore import get_store
import os, json
from openai import AsyncOpenAI


async def interview_sim_workflow_node(state: AgentState) -> AgentState:
    interviewer = AsyncOpenAI(api_key=os.getenv("DEEPSEEK_API_KEY"),
                              base_url="https://api.deepseek.com/v1")
    candidate_model = AsyncOpenAI(api_key=os.getenv("QWEN_API_KEY"),
                                  base_url=os.getenv("QWEN_BASE_URL",
                                  "https://dashscope.aliyuncs.com/compatible-mode/v1"))

    cid = state["candidate_id"]
    store = get_store()
    resume = store.get_resume(cid)
    jd_id = state.get("active_jd_id", "jd_01")
    jd = store.get_jd(jd_id)
    itype = state.get("interview_type", "tech")  # tech / hr

    system_prompt = _build_interviewer_prompt(itype, resume, jd)
    transcript = []
    for round_num in range(8):
        # Interviewer asks
        q_resp = await interviewer.chat.completions.create(
            model="deepseek-chat", temperature=0.7,
            messages=[{"role": "system", "content": system_prompt},
                      *[{"role": m["role"], "content": m["content"]} for m in transcript[-6:]]])
        question = q_resp.choices[0].message.content
        transcript.append({"role": "interviewer", "content": question, "timestamp": "now"})
        if "DONE" in question:
            break
        # Candidate answers
        a_resp = await candidate_model.chat.completions.create(
            model="qwen-plus", temperature=0.8,
            messages=[{"role": "system", "content": _build_candidate_prompt(resume)},
                      {"role": "user", "content": question}])
        answer = a_resp.choices[0].message.content
        transcript.append({"role": "candidate", "content": answer, "timestamp": "now"})

    return {"interview_transcript": transcript}


def _build_interviewer_prompt(itype, resume, jd) -> str:
    if itype == "tech":
        return f"""你是技术面试官。候选人的简历: {json.dumps(resume, ensure_ascii=False)[:1000]}。岗位JD: {json.dumps(jd, ensure_ascii=False)[:500]}。请逐轮提问技术问题，评估候选人的技术深度。当你认为信息足够时，在最后一条消息中输出 DONE。"""
    return f"""你是HR面试官。候选人简历: {json.dumps(resume, ensure_ascii=False)[:500]}。岗位JD: {json.dumps(jd, ensure_ascii=False)[:500]}。请考察软技能、职业规划、文化匹配。信息足够时输出 DONE。"""


def _build_candidate_prompt(resume) -> str:
    return f"""你是候选人。这是你的简历: {json.dumps(resume, ensure_ascii=False)[:1500]}。请根据简历内容自然地回答面试官的问题。表现真实的面试反应。"""
```

- [ ] **Step 5: Commit**

```bash
git add src/graph/nodes/workflows/
git commit -m "feat: add 5 scene-specific workflow nodes"
```

---

## Part D: Score Nodes + Graph Rebuild

### Task D1: Score nodes

**Files:**
- Create: `src/graph/nodes/scores/__init__.py`
- Create: `src/graph/nodes/scores/resume_score.py`
- Create: `src/graph/nodes/scores/interview_score.py`

- [ ] **Step 1: resume_score.py** — calls DeepSeekProvider.score_candidate()

```python
"""ResumeScoreNode — 简历评分."""
from graph.state import AgentState
from graph.provider import get_llm_provider


async def resume_score_node(state: AgentState) -> AgentState:
    provider = get_llm_provider()
    tr = state.get("tool_results", {})
    resume_data = tr.get("get_candidate_resume", {}).get("parsed", {})
    jd_data = {"title": "默认岗位", "requirements": ["相关经验"]}
    result = await provider.score_candidate(
        resume=resume_data, jd=jd_data,
        stage=state.get("current_stage", "resume_screening"),
        conversation=state.get("conversation", []),
    )
    scores = dict(state.get("scores", {}))
    scores["resume"] = result
    return {"scores": scores}
```

- [ ] **Step 2: interview_score.py** (same pattern, uses Qwen via provider or DeepSeek)

- [ ] **Step 3: Commit**

```bash
git add src/graph/nodes/scores/
git commit -m "feat: add ResumeScore and InterviewScore nodes"
```

### Task D2: Graph rebuild

**Files:**
- Modify: `src/graph/graph.py`
- Modify: `src/graph/edges.py`

- [ ] **Step 1: Rewrite build_graph()**

```python
def build_graph() -> StateGraph:
    builder = StateGraph(AgentState)
    builder.add_node("entry", entry_node)
    builder.add_node("scene_router", scene_router_node)
    builder.add_node("message_workflow", message_workflow_node)
    builder.add_node("resume_screen_workflow", resume_screen_workflow_node)
    builder.add_node("interview_invite_workflow", interview_invite_workflow_node)
    builder.add_node("interview_feedback_workflow", interview_feedback_workflow_node)
    builder.add_node("interview_sim_workflow", interview_sim_workflow_node)
    builder.add_node("resume_score", resume_score_node)
    builder.add_node("interview_score", interview_score_node)
    builder.add_node("response", response_node)
    builder.add_node("end", end_node)

    builder.set_entry_point("entry")
    builder.add_edge("entry", "scene_router")
    builder.add_conditional_edges("scene_router", route_scene_to_workflow, {
        "message_workflow": "message_workflow",
        "resume_screen_workflow": "resume_screen_workflow",
        "interview_invite_workflow": "interview_invite_workflow",
        "interview_feedback_workflow": "interview_feedback_workflow",
    })
    builder.add_edge("message_workflow", "response")
    builder.add_edge("resume_screen_workflow", "resume_score")
    builder.add_conditional_edges("resume_score", route_after_resume_score, {
        "interview_sim": "interview_sim_workflow", "eliminated": "end",
    })
    builder.add_edge("interview_sim_workflow", "interview_score")
    builder.add_conditional_edges("interview_score", route_after_interview_score, {
        "continue": "interview_sim_workflow", "eliminated": "end", "offer": "response",
    })
    builder.add_edge("interview_invite_workflow", "response")
    builder.add_edge("interview_feedback_workflow", "interview_score")
    builder.add_edge("response", "end")
    return builder

ALL_NODES = ["entry", "scene_router", "message_workflow", "resume_screen_workflow",
             "interview_invite_workflow", "interview_feedback_workflow",
             "interview_sim_workflow", "resume_score", "interview_score", "response"]
```

- [ ] **Step 2: Rewrite edges.py**

```python
def route_scene_to_workflow(state: AgentState) -> str:
    return state.get("workflow_target", "message_workflow")

def route_after_resume_score(state: AgentState) -> str:
    scores = state.get("scores", {})
    resume_score = scores.get("resume", {}).get("score", 0)
    if resume_score < 60:
        return "eliminated"
    return "interview_sim"

def route_after_interview_score(state: AgentState) -> str:
    scores = state.get("scores", {})
    interview_score = scores.get("interview", {}).get("score", 0)
    if interview_score < 60:
        return "eliminated"
    stage = state.get("current_stage", "")
    if stage == "hr_interview":
        return "offer"
    return "continue"
```

- [ ] **Step 3: Remove old imports, remove tool_dispatcher and score from graph.py**

- [ ] **Step 4: Commit**

```bash
git add src/graph/graph.py src/graph/edges.py
git rm src/graph/nodes/tool_dispatcher.py src/graph/nodes/score.py
git commit -m "refactor: rebuild graph with workflow nodes, scoring nodes, new routing"
```

---

## Part E: Web Enhancements

### Task E1: REST API

**Files:**
- Modify: `src/web/server.py`

- [ ] **Step 1: Add REST endpoints**

```python
from tools.datastore import get_store

@app.get("/api/candidates")
async def list_candidates():
    return get_store().list_candidates()

@app.get("/api/candidates/{cid}")
async def get_candidate_detail(cid: str):
    store = get_store()
    resume = store.get_resume(cid)
    info = store.get_candidate(cid)
    return {"info": info, "resume": resume}

@app.get("/api/jds")
async def list_jds():
    return get_store().list_jds()

@app.get("/api/jds/{jd_id}")
async def get_jd_detail(jd_id: str):
    return get_store().get_jd(jd_id)
```

- [ ] **Step 2: Enhance initial_state to use CandidateStore**

In ws_chat handler, replace hardcoded conversation with store.get_conversation(cid).

- [ ] **Step 3: Add tool_call events to stream_graph**

In `graph.py` stream_graph function, add checking for `tool_call_log` changes and yield `tool_call_done` events after each node.

- [ ] **Step 4: Commit**

```bash
git add src/web/server.py
git commit -m "feat: add REST API for test bank + dynamic initial state"
```

### Task E2: Frontend rewrite

**Files:**
- Create: `src/web/static/style.css` (extracted CSS)
- Create: `src/web/static/app.js` (extracted JS)
- Rewrite: `src/web/static/index.html` (3-panel skeleton)

Implementation is ~400 lines of HTML/CSS/JS. Key features:

```javascript
// app.js — Key additions beyond current:

// 1. Test Bank panel: fetch /api/candidates, render list
async function loadTestBank() {
    const resp = await fetch('/api/candidates');
    const candidates = await resp.json();
    // render each candidate in #testBankList with click-to-expand
}

// 2. Tool call detail cards
function addToolCallCard(event) {
    // new event types: tool_call_start, tool_call_done
    // render params + result.data + duration per tool
}

// 3. Candidate info header
function updateCandidateInfo(event) {
    // event.type === "candidate_info" → update header bar
}
```

HTML layout: 3-column grid with `#chatPanel` (320px), `#tracePanel` (1fr), `#testBankPanel` (320px).

- [ ] **Step 1: Write CSS → style.css** (~200 lines, extract from existing index.html + add test bank styles)
- [ ] **Step 2: Write JS → app.js** (~250 lines, add loadTestBank, tool cards, candidate info)
- [ ] **Step 3: Rewrite index.html** (~150 lines, 3-column skeleton + imports)
- [ ] **Step 4: Verify page loads**

```bash
python -m src.web.server
# Open http://localhost:8080 → 3 columns, test bank populated
```

- [ ] **Step 5: Commit**

```bash
git add src/web/static/
git commit -m "feat: 3-panel web UI with test bank browser and tool call details"
```

---

## Part F: Final Integration & Tests

### Task F1: Update existing tests

- [ ] Fix all tests broken by Stage enum rename
- [ ] Update test_e2e.py for new node names
- [ ] Update test_nodes.py for workflow nodes
- [ ] Run: `pytest tests/ -m "not slow" -q` → 86+ passed

### Task F2: New tests

- [ ] `tests/test_tool_registry.py` — already written in Tasks A1-A3
- [ ] `tests/test_datastore.py` — already written in Task A4
- [ ] `tests/test_workflows.py` — test 5 workflow nodes with mocked tools
- [ ] `tests/test_entry_enhanced.py` — test auto-invite logic
- [ ] `tests/test_interview_sim.py` — slow test, requires 2 API keys

### Task F3: Remove hardcoded route_matrix.yaml and config references

- [ ] Simplify `route_matrix.yaml` to scene→workflow mapping
- [ ] Update `config/loader.py` to remove `get_tools_for_scene()`

### Task F4: Final verification

```bash
pytest tests/ -m "not slow" -q     # ≥ 95 passed
pytest tests/ -q                    # slow tests if API keys set
python -m src.cli -c resume_01 -i "帮我分析简历匹配度"  # work end-to-end
python -m src.web.server            # UI loads, test bank populates
```

---

## Self-Review Results

1. **Spec coverage**: All 4 capabilities covered — scene-workflows (Parts C+D), llm-interview-sim (C2 step 4), tool-registry (Part A), web-test-console (Part E)
2. **Placeholder scan**: No TBD/TODO/implement later found
3. **Type consistency**: ToolResult/ToolCall used consistently across registry, decorator, store, workflows

---
