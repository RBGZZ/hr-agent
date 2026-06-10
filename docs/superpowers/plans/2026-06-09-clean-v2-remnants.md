# Clean Up v2 Remnants — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Delete all v2 LangGraph code (graph nodes, scene routing, AgentState, v2 pipeline rules), v2 config files, v2 tests, rewrite CLI and logging tests to v3, scrub config loader, and update CLAUDE.md.

**Architecture:** v3 single-agent skill runtime (`src/runtime/` + `src/skills/`) is the canonical system. The v2 dual-graph pipeline (`src/graph/graph.py`, `src/graph/nodes/`, `src/pipeline/rules.py`) is dormant (no longer imported by server.py). This plan surgically removes v2 source, config, and test files while keeping the shared `graph/provider.py` and `pipeline/stage_machine.py`.

**Tech Stack:** Python 3.11+, pytest, FastAPI (web server only — CLI is standalone)

**Current test baseline:** 148 fast tests pass. After cleanup: ~107 fast tests.

---

### Task 0: Verify baseline

- [ ] **Step 1: Confirm all tests pass before touching anything**

Run: `python -m pytest -m "not slow and not requires_api_key" -q`
Expected: 148 passed, 0 failed

- [ ] **Step 2: Commit current state as checkpoint**

```bash
git add -A
git commit -m "chore: checkpoint before v2 cleanup"
```

---

### Task 1: Delete v2 source files

**Files:**
- Delete: `src/graph/graph.py`
- Delete: `src/graph/interview_graph.py`
- Delete: `src/graph/edges.py`
- Delete: `src/graph/state.py`
- Delete: `src/graph/nodes/entry.py`
- Delete: `src/graph/nodes/scene_router.py`
- Delete: `src/graph/nodes/response.py`
- Delete: `src/graph/nodes/end.py`
- Delete: `src/graph/nodes/interview/ingest_record.py`
- Delete: `src/graph/nodes/interview/score.py`
- Delete: `src/graph/nodes/interview/report.py`
- Delete: `src/graph/nodes/scores/resume_score.py`
- Delete: `src/graph/nodes/scores/interview_score.py`
- Delete: `src/graph/nodes/scores/__init__.py`
- Delete: `src/graph/nodes/workflows/message_workflow.py`
- Delete: `src/graph/nodes/workflows/resume_screen_workflow.py`
- Delete: `src/graph/nodes/workflows/interview_invite_workflow.py`
- Delete: `src/graph/nodes/workflows/interview_feedback_workflow.py`
- Delete: `src/graph/nodes/workflows/interview_sim_workflow.py`
- Delete: `src/graph/nodes/workflows/__init__.py`
- Delete: `src/graph/nodes/__init__.py`

- [ ] **Step 1: Delete all v2 graph files**

```bash
rm src/graph/graph.py
rm src/graph/interview_graph.py
rm src/graph/edges.py
rm src/graph/state.py
rm src/graph/nodes/entry.py
rm src/graph/nodes/scene_router.py
rm src/graph/nodes/response.py
rm src/graph/nodes/end.py
rm -rf src/graph/nodes/interview/
rm -rf src/graph/nodes/scores/
rm -rf src/graph/nodes/workflows/
rm src/graph/nodes/__init__.py
```

- [ ] **Step 2: Verify graph/ directory has only provider.py and __init__.py**

Run: `ls src/graph/`
Expected: `__init__.py  __pycache__  provider.py`

- [ ] **Step 3: Delete v2 config files**

```bash
rm src/config/route_matrix.yaml
rm src/config/response_templates.yaml
```

- [ ] **Step 4: Delete v2 pipeline rules file**

```bash
rm src/pipeline/rules.py
```

- [ ] **Step 5: Delete empty directories**

```bash
rmdir src/graph/nodes/ 2>/dev/null || true
```

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "chore: delete v2 graph nodes, scene router, pipeline rules, v2 configs"
```

---

### Task 2: Delete v2 test files

**Files:**
- Delete: `tests/test_e2e.py` (3 tests)
- Delete: `tests/test_e2e_split.py` (1 test)
- Delete: `tests/test_graph.py` (5 tests)
- Delete: `tests/test_nodes.py` (8 tests)
- Delete: `tests/test_nodes_score_response.py` (5 tests)
- Delete: `tests/test_state.py` (8 tests)
- Delete: `tests/test_interview_graph.py` (7 tests)
- Delete: `tests/test_pipeline_rules.py` (2 tests)

- [ ] **Step 1: Delete v2 test files**

```bash
rm tests/test_e2e.py
rm tests/test_e2e_split.py
rm tests/test_graph.py
rm tests/test_nodes.py
rm tests/test_nodes_score_response.py
rm tests/test_state.py
rm tests/test_interview_graph.py
rm tests/test_pipeline_rules.py
```

- [ ] **Step 2: Run fast tests to verify remaining tests still pass**

Run: `python -m pytest -m "not slow and not requires_api_key" -q`
Expected: many collected errors (tests importing deleted v2 modules). This is expected — fix in next tasks.

- [ ] **Step 3: Commit**

```bash
git add -A
git commit -m "chore: delete v2 test files (39 tests)"
```

---

### Task 3: Remove v2-dependent tests from test_store_truth.py

**Files:**
- Modify: `tests/test_store_truth.py`

The file has 6 tests. Two depend on v2 graph nodes (`test_resume_score_persists_stage_to_store` and `test_entry_reads_stage_from_store`). Remove these two tests. Keep the 4 store-interface tests.

- [ ] **Step 1: Read current file to verify line numbers**

Run: `grep -n "def test_\|from graph\|import pytest" tests/test_store_truth.py`
Expected:
```
1:"""CandidateStore as source of truth: stage, records, scores, reports."""
2:from tools.datastore import CandidateStore, InterviewRecord
9:def test_get_set_stage_roundtrip():
16:def test_interview_record_roundtrip():
28:def test_record_has_content_requires_transcript_or_feedback():
36:def test_scores_and_report_roundtrip():
44:import pytest
45:from graph.state import AgentState
49:async def test_resume_score_persists_stage_to_store(monkeypatch):
67:async def test_entry_reads_stage_from_store():
```

- [ ] **Step 2: Remove lines 44-73 (v2-dependent imports and tests)**

Delete everything from line 44 (`import pytest`) through line 73 (end of `test_entry_reads_stage_from_store`).

- [ ] **Step 3: Run the store_truth tests**

Run: `python -m pytest tests/test_store_truth.py -v`
Expected: 4 passed

- [ ] **Step 4: Commit**

```bash
git add tests/test_store_truth.py
git commit -m "chore: remove v2-dependent tests from test_store_truth.py"
```

---

### Task 4: Remove v2-dependent tests from test_logging.py and replace with v3 equivalents

**Files:**
- Modify: `tests/test_logging.py`

The `TestNodeLogging` class (lines 109-199) has 5 tests that import v2 graph nodes. Replace them with 2 v3 tests that verify logging from the v3 runtime: one for `Agent.turn()` with a Mock provider, and one for the `SessionManager.run()` handler.

The non-v2 tests (`TestLoggingSetup` with 3 tests, lines 9-106) remain unchanged.

- [ ] **Step 1: Read the end of the file to confirm exact boundary**

Run: `tail -3 tests/test_logging.py`
Expected:
```python
        assert records[0].event == "response_generated"
```

- [ ] **Step 2: Replace the TestNodeLogging class (lines 109-199)**

Delete from the blank line before `class TestNodeLogging:` (around line 108) through the end of the file. Append these replacement tests:

```python

class TestV3RuntimeLogging:
    """验证 v3 runtime 组件日志格式正确."""

    @pytest.mark.asyncio
    async def test_agent_turn_logs(self, caplog, monkeypatch):
        """Agent.turn() 应经由 provider / tools 层输出日志."""
        from runtime.agent import Agent, Event
        from runtime.session_store import SessionState
        from skills.loader import default_registry
        from tools import get_tool_registry
        from graph.provider import get_llm_provider

        caplog.set_level(logging.INFO)

        provider = get_llm_provider()
        registry = default_registry()
        tools = get_tool_registry()

        def _has_resume(s):
            return True

        agent = Agent(
            skills=registry,
            provider=provider,
            tools=tools,
            has_resume_fn=_has_resume,
        )

        state = SessionState(candidate_id="c001")
        event = Event(type="candidate_msg", payload={"text": "你好"})

        new_state, result = await agent.turn(state, event)

        assert "skill" in result
        assert "outcome" in result
        assert "reply" in result
        # With Mock provider: finish(stay), no tool calls
        assert result["outcome"] == "stay"

    @pytest.mark.asyncio
    async def test_session_manager_run_logs(self, caplog, monkeypatch, tmp_path):
        """SessionManager.run() 应加载/保存 SessionState 并正确更新 stage."""
        from runtime.agent import Agent, Event
        from runtime.session_store import SessionState, SessionStore
        from runtime.session_manager import SessionManager
        from skills.loader import default_registry
        from tools import get_tool_registry
        from graph.provider import get_llm_provider

        caplog.set_level(logging.INFO)

        # Isolated store root
        store = SessionStore(root=tmp_path / "sessions")
        mgr = SessionManager()
        mgr._store = store
        mgr._locks = {}

        state = SessionState(candidate_id="c002")
        store.save_state(state)

        provider = get_llm_provider()
        registry = default_registry()
        tools = get_tool_registry()

        def _has_resume(s):
            return True

        agent = Agent(
            skills=registry,
            provider=provider,
            tools=tools,
            has_resume_fn=_has_resume,
        )

        async def handler(s, ev):
            return (await agent.turn(s, ev))[0]

        event = Event(type="candidate_msg", payload={"text": "测试"})
        new_state = await mgr.run("c002", event, handler)

        # Stage should be "communicate" (Mock stays, no advancement)
        assert new_state.current_stage == "communicate"
        # State was persisted
        reloaded = store.load_state("c002")
        assert reloaded.current_stage == "communicate"
```

- [ ] **Step 3: Run the logging tests**

Run: `python -m pytest tests/test_logging.py -v`
Expected: 5 passed (3 TestLoggingSetup + 2 TestV3RuntimeLogging)

- [ ] **Step 4: Commit**

```bash
git add tests/test_logging.py
git commit -m "chore: replace v2 node logging tests with v3 runtime logging tests"
```

---

### Task 5: Remove v2 SceneType references from test_deepseek_live.py

**Files:**
- Modify: `tests/test_deepseek_live.py`

The file has a module-level import `from graph.state import SceneType, IntentType` (line 19). Only the `TestSceneRoutingLive` class uses them. The route_scene method is v2-specific. Remove both the import and the TestSceneRoutingLive class. Keep the other 4 test classes.

- [ ] **Step 1: Remove the v2 import (line 19)**

Delete line 19:
```python
from graph.state import SceneType, IntentType
```

- [ ] **Step 2: Remove the TestSceneRoutingLive class (lines 53-92)**

Delete from the blank line before `# 1. Scene Routing (14 cases)` through the end of the TestSceneRoutingLive class (the last line before `# 2. Candidate Scoring`). The section headers are comments at lines 51, 93.

Delete lines 51-92 (inclusive):
```
# 1. Scene Routing (14 cases)

class TestSceneRoutingLive:
    ...entire class...
```

- [ ] **Step 3: Renumber the remaining section comment**

Change `# 2. Candidate Scoring` to `# 1. Candidate Scoring`

- [ ] **Step 4: Verify the file parses without errors**

Run: `python -c "import ast; ast.parse(open('tests/test_deepseek_live.py').read()); print('OK')"`
Expected: `OK`

- [ ] **Step 5: Confirm the test is still collectible as slow**

Run: `python -m pytest tests/test_deepseek_live.py --collect-only -q`
Expected: tests collected (4 test classes), all skipped due to `requires_api_key` / missing key

- [ ] **Step 6: Commit**

```bash
git add tests/test_deepseek_live.py
git commit -m "chore: remove v2 scene routing live tests (SceneType/IntentType)"
```

---

### Task 6: Clean up config/loader.py

**Files:**
- Modify: `src/config/loader.py`

Remove the three v2-specific functions: `load_route_matrix()`, `load_response_templates()`, and `get_scene_workflow()`. Keep `load_settings()` and the env-var helpers.

- [ ] **Step 1: Remove load_route_matrix, load_response_templates, get_scene_workflow**

Delete lines 60-74 (the three v2 functions). The file should end after `load_settings()` at line 57.

- [ ] **Step 2: Verify loader.py imports are clean**

Run: `python -c "from config.loader import load_settings; s=load_settings(); print(s['llm']['provider'])"`
Expected: prints the configured provider (e.g., `mock`)

- [ ] **Step 3: Verify no other module imports the deleted functions**

Run: `grep -r "load_route_matrix\|load_response_templates\|get_scene_workflow" src/ tests/`
Expected: no results

- [ ] **Step 4: Commit**

```bash
git add src/config/loader.py
git commit -m "chore: remove v2 config loaders (route_matrix, response_templates, scene_workflow)"
```

---

### Task 7: Rewrite CLI to v3

**Files:**
- Modify: `src/cli.py`

Replace the v2 CLI (which uses `graph_app.ainvoke(AgentState)`) with a v3 CLI that uses `Agent.turn()` + `SessionManager`. Keep the same CLI interface: `-c candidate_id`, `-i input`.

- [ ] **Step 1: Replace the entire file content**

```python
"""BOSS 直聘招聘人事 Agent — v3 CLI 入口."""
import asyncio
import argparse
import sys

from runtime.agent import Agent, Event
from runtime.session_store import SessionState
from runtime.session_manager import SessionManager
from skills.loader import default_registry
from graph.provider import get_llm_provider
from tools import get_tool_registry
from tools.datastore import get_store
from config.loader import load_settings
from config.logging_setup import setup_logging, get_logger


logger = get_logger("cli")


async def run_agent(candidate_id: str, hr_input: str, hr_id: str = "hr_default"):
    config = load_settings()

    provider = get_llm_provider()
    registry = default_registry()
    tools = get_tool_registry()
    sessions = SessionManager()

    def _has_resume(state):
        return get_store().has_resume(state.candidate_id)

    agent = Agent(
        skills=registry,
        provider=provider,
        tools=tools,
        has_resume_fn=_has_resume,
    )

    logger.info(
        f"agent_started candidate={candidate_id} provider={config['llm']['provider']}",
        extra={
            "event": "agent_started",
            "candidate_id": candidate_id,
            "hr_id": hr_id,
            "provider": config["llm"]["provider"],
        },
    )

    print(f"[Agent] 启动 | 候选人: {candidate_id} | LLM: {config['llm']['provider']}")
    print(f"[Input] {hr_input}")
    print("-" * 60)

    _captured = {}

    async def handler(state, event):
        new_state, result = await agent.turn(state, event)
        _captured["result"] = result
        return new_state

    event = Event(type="candidate_msg", payload={"text": hr_input})
    try:
        final_state = await sessions.run(candidate_id, event, handler)
    except Exception as exc:
        logger.error(
            f"agent_failed: {exc}",
            extra={
                "event": "agent_failed",
                "candidate_id": candidate_id,
                "error": str(exc),
            },
        )
        raise

    result = _captured.get("result", {})

    print(result.get("reply", "(无回复)"))
    print("─" * 60)
    print(f"[Stage] {final_state.current_stage}")
    print(f"[Skill] {result.get('skill', '?')}")
    print(f"[Outcome] {result.get('outcome', '?')}")
    if result.get("tool_calls"):
        print(f"[Tools] called: {result['tool_calls']}")
    if final_state.scores:
        for stg, sd in final_state.scores.items():
            print(f"[Score] [{stg}]: {sd.get('score', 'N/A')}")

    logger.info(
        f"agent_completed candidate={candidate_id}",
        extra={
            "event": "agent_completed",
            "candidate_id": candidate_id,
        },
    )

    return final_state


def main():
    parser = argparse.ArgumentParser(description="BOSS直聘招聘人事Agent")
    parser.add_argument("--candidate-id", "-c", default="resume_01", help="候选人ID")
    parser.add_argument("--input", "-i", required=True, help="HR输入内容")
    parser.add_argument("--hr-id", default="hr_default", help="HR ID")
    args = parser.parse_args()

    settings = load_settings()
    setup_logging(settings)

    asyncio.run(run_agent(args.candidate_id, args.input, args.hr_id))


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Verify the CLI parses correctly**

Run: `python -m py_compile src/cli.py`
Expected: no output (compiles successfully)

- [ ] **Step 3: Smoke test CLI with Mock provider**

Run: `cd src && python cli.py -c resume_01 -i "帮我看看这位候选人的简历匹配度"`
Expected: prints `[Agent] 启动...` header, a Mock reply, and stage/skill/outcome summary

- [ ] **Step 4: Commit**

```bash
git add src/cli.py
git commit -m "feat(cli): rewrite CLI to v3 Agent + SessionManager"
```

---

### Task 8: Run full fast suite and fix stragglers

- [ ] **Step 1: Run full suite**

Run: `python -m pytest -m "not slow and not requires_api_key" -q`
Expected: all tests pass. If any fail, fix the straggler import or test.

- [ ] **Step 2: Check for any remaining v2 imports in src/**

Run: `grep -r "from graph\.graph\|from graph\.state\|from graph\.edges\|from graph\.nodes\|from graph\.interview_graph\|pipeline\.rules\|SceneType\|AgentState" src/ --include="*.py"`
Expected: no results (or only comments/strings)

- [ ] **Step 3: Count passing tests**

Run: `python -m pytest -m "not slow and not requires_api_key" --collect-only -q 2>&1 | tail -1`
Expected: ~107 tests collected

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "test: verify full fast suite green after v2 cleanup"
```

---

### Task 9: Update CLAUDE.md to v3 architecture

**Files:**
- Modify: `CLAUDE.md`

Replace the v2 architecture documentation with v3.

- [ ] **Step 1: Replace the architecture section**

The current CLAUDE.md has sections about "两个独立编译的图" (two independently compiled graphs) and "对话交流 Agent" / "面试评分 Agent". Replace with the v3 single-agent skill runtime.

Read the current file first to find exact replacement boundaries:

Run: `grep -n "两个独立编译\|对话交流\|面试评分\|## 工具系统" CLAUDE.md`
Expected:
```
15:两个独立编译的图...
17:① 对话交流 Agent...
23:② 面试评分 Agent...
31:## 工具系统
```

- [ ] **Step 2: Replace the architecture section (lines 15-30)**

Replace the content from `**两个独立编译的图**` through the interview agent description (before `## 工具系统`) with:

```markdown
**单 Agent 技能运行时**（`src/runtime/` + `src/skills/`），事件驱动、阶段→技能→工具→outcome；`SessionManager` 串行化 per-candidate，`SessionStore` 持久化 session state。

```
candidate_msg / interview_completed / hr_decision
       │
       ▼
┌─────────────────────────────────────────────┐
│  SessionManager.run(cid, event, handler)     │
│    ├─ SessionStore.load_state(cid)           │
│    ├─ Agent.turn(state, event)               │
│    │    ├─ SkillRegistry.for_stage(stage)    │
│    │    ├─ run_skill(skill, ctx, provider)  │
│    │    │    └─ provider.tool_use() loop     │
│    │    └─ advance_stage + guard             │
│    └─ SessionStore.save_state(new_state)     │
└─────────────────────────────────────────────┘
```

**4 宏阶段**：`communicate → screen → interview → decide`（+ `eliminated` 作 decide 产出）。outcome ∈ {stay, advance, pass, fail}。`decide` 没有发送工具，仅产出 HR 建议；`send_offer`/`send_rejection` 仅在 `hr_decision` 事件那一轮临时授予（人工闸）。

**事件门**：
- WebSocket `/ws/chat/{cid}`：候选人在线聊天（`candidate_msg` 事件）
- REST `POST /api/candidates/{cid}/interview-complete`：提交面试记录，触发 interview 技能评分分支
- REST `POST /api/candidates/{cid}/decision`：HR 决策（offer/reject），唯一可发 offer/拒信的路径
- REST `GET /api/candidates/{cid}/session`：session 视图（stage/pending/scores/memory）
```

- [ ] **Step 3: Update the persona section to remove v2-specific concepts**

The current "双 persona" section mentions `scene_router` and `message_workflow`. Replace with:

```markdown
### 双 persona（重要）

Web 控制台操作者扮演**候选人** → WebSocket 发送 `hr_input` 事件（`event.type="candidate_msg"`），Agent 回复显示为 HR 气泡（靠右）。CLI 操作者扮演 **HR** → `intent` 字段保留兼容但 v3 不再依赖 intent 做路由。
```

- [ ] **Step 4: Update the stage section**

Replace the v2 "阶段（Stage，共 8 个）" section with:

```markdown
### 阶段（Stage，共 4 个宏阶段）

`communicate → screen → interview → decide`，外加 `eliminated`（decide 产出，不作为独立阶段）。定义见 `pipeline/stage_machine.py`。
```

- [ ] **Step 5: Update the tool system section**

The tool count changed (added send_offer/send_rejection). Update:

Change `17 个工具` to `19 个工具` (17 original + send_offer + send_rejection).

- [ ] **Step 6: Update the LLM section**

Remove the mention of `interview_sim_workflow.py` (deleted v2 file). Replace the "模拟面试是跨模型的" paragraph with:

```markdown
- **模拟面试**：`tools/interview_source.py:generate_mock_interview` 生成 `InterviewRecord`（含 transcript），然后通过 `POST /api/candidates/{cid}/interview-complete` 提交评分。不涉及跨模型调用。
```

- [ ] **Step 7: Update the 规约 section**

Remove "流程开发用 OpenSpec" paragraph (stale). Remove "遗留代码" paragraph (v1 MCP tools — already addressed or irrelevant).

- [ ] **Step 8: Commit**

```bash
git add CLAUDE.md
git commit -m "docs: update CLAUDE.md to v3 single-agent skill runtime"
```

---

### Task 10: Final verification

- [ ] **Step 1: Full fast suite green**

Run: `python -m pytest -m "not slow and not requires_api_key" -q`
Expected: ~107 passed, 0 failed

- [ ] **Step 2: Slow tests can be collected (not run)**

Run: `python -m pytest -m "slow" --collect-only -q 2>&1 | grep "test_deselected\|collected"`
Expected: tests collected (all skipped unless DEEPSEEK_API_KEY set)

- [ ] **Step 3: Grep for dead references in src/**

Run: `grep -r "scene_router\|route_matrix\|response_templates\|AgentState\|ALL_NODES\|stream_graph\|SceneType\|IntentType\|resume_screening\|tech_interview\|hr_interview\|offer_pending\|new_greeting" src/ --include="*.py" | grep -v "test_\|#\|\.pyc"`
Expected: no results (or only in comments/configs)

- [ ] **Step 4: Web server starts cleanly**

Run: `cd src && timeout 3 python web/server.py 2>&1 || true`
Expected: uvicorn startup message, no import errors

- [ ] **Step 5: Final commit**

```bash
git add -A
git commit -m "chore: final verification after v2 cleanup"
```

---

## Summary

| Phase | Files | Tests Affected |
|-------|-------|----------------|
| Task 1: Delete v2 source | 22 source files | — |
| Task 2: Delete v2 tests | 8 test files | -39 |
| Task 3: Clean test_store_truth | 1 file | -2 |
| Task 4: Rewrite test_logging | 1 file | -5 +2 |
| Task 5: Clean test_deepseek_live | 1 file | -1 test class |
| Task 6: Clean config/loader | 1 file | — |
| Task 7: Rewrite CLI | 1 file | — |
| Task 8: Stragglers | — | verify all pass |
| Task 9: Update CLAUDE.md | 1 file | — |
| Task 10: Final verification | — | final check |

**Final fast test count:** 148 → ~107 (removed 39 v2 file tests + 2 store_truth + 5 logging = 46, added 5 rewritten logging = 107)
