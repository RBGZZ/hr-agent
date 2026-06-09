"""ToolDispatcherNode — 根据场景查询路由矩阵并调用 MCP 工具."""
from graph.state import AgentState
from config.loader import get_tools_for_scene
from config.logging_setup import get_logger

logger = get_logger("graph.tool_dispatcher")

TOOL_STAGE_TRIGGERS = {
    "schedule_interview": {
        "status": "scheduled",
        "new_stage": "tech_interview",
    },
    "cancel_interview": {
        "success": True,
        "new_stage": "resume_screening",
    },
}


async def _call_mcp_tool(tool_name: str, state: AgentState) -> dict:
    """调用单个 MCP 工具（Mock 实现）."""
    from mcp_server.tools.candidates import (
        get_candidate_state, search_candidates, update_candidate_stage,
        add_candidate_tag, get_candidate_resume,
    )
    from mcp_server.tools.communication import (
        send_message, get_conversation_history, send_greeting,
    )
    from mcp_server.tools.resume import parse_resume, match_jd, save_score
    from mcp_server.tools.interview import (
        schedule_interview, get_interview_feedback, cancel_interview,
    )
    from mcp_server.tools.pipeline import (
        get_pipeline_stats, get_stage_history, get_upcoming_interviews,
    )

    cid = state.get("candidate_id", "")

    handlers = {
        "get_candidate_state": lambda: get_candidate_state(cid),
        "get_candidate_resume": lambda: get_candidate_resume(cid),
        "match_jd": lambda: match_jd(cid, "jd_default"),
        "send_message": lambda: send_message(cid, state.get("last_hr_input", "")),
        "get_conversation_history": lambda: get_conversation_history(cid, 20),
        "schedule_interview": lambda: schedule_interview(cid, "2026-06-15T15:00", "online"),
        "get_interview_feedback": lambda: get_interview_feedback(
            state.get("tool_results", {}).get("schedule_interview", {}).get("interview_id", "int_default")
        ),
        "cancel_interview": lambda: cancel_interview("int_default", "HR取消"),
        "get_pipeline_stats": lambda: get_pipeline_stats(state.get("hr_id", "hr_default")),
        "get_stage_history": lambda: get_stage_history(cid),
        "get_upcoming_interviews": lambda: get_upcoming_interviews(state.get("hr_id", "hr_default")),
        "save_score": lambda: save_score(cid, state.get("current_stage", ""), state.get("scores", {})),
        "search_candidates": lambda: search_candidates({}),
        "update_candidate_stage": lambda: update_candidate_stage(cid, state.get("current_stage", "")),
        "add_candidate_tag": lambda: add_candidate_tag(cid, ""),
        "parse_resume": lambda: parse_resume(""),
        "send_greeting": lambda: send_greeting(cid),
    }

    handler = handlers.get(tool_name)
    if handler:
        return handler()
    return {"error": f"Unknown tool: {tool_name}"}


def _check_stage_migration(tool_name: str, result: dict) -> tuple:
    trigger = TOOL_STAGE_TRIGGERS.get(tool_name)
    if trigger:
        key = "status" if "status" in trigger else "success"
        if result.get(key) == trigger[key]:
            return True, trigger["new_stage"]
    return False, None


async def tool_dispatcher_node(state: AgentState) -> AgentState:
    stage = state.get("current_stage", "new_greeting")
    scene = state.get("detected_scene", "general_chat")

    tools = get_tools_for_scene(stage, scene)

    if not tools:
        logger.warning(
            f"unsupported_scene stage={stage} scene={scene}",
            extra={
                "event": "unsupported_scene",
                "candidate_id": state.get("candidate_id", ""),
                "stage": stage,
                "scene": scene,
            },
        )
        return {
            "tool_results": state.get("tool_results", {}),
            "tool_call_log": state.get("tool_call_log", []),
            "error": f"unsupported_scene: ({stage}, {scene})",
        }

    tool_results = dict(state.get("tool_results", {}))
    tool_call_log = list(state.get("tool_call_log", []))
    new_stage = None

    for tool_name in tools:
        result = await _call_mcp_tool(tool_name, state)
        tool_results[tool_name] = result
        tool_call_log.append({"tool": tool_name, "result": result})

        migrated, next_stage = _check_stage_migration(tool_name, result)
        if migrated and next_stage:
            new_stage = next_stage

    logger.info(
        f"stage={stage} scene={scene} tools={tools} migrated={new_stage}",
        extra={
            "event": "tools_dispatched",
            "candidate_id": state.get("candidate_id", ""),
            "stage": stage,
            "scene": scene,
            "tools": tools,
            "stage_migrated": new_stage,
        },
    )

    updates: AgentState = {
        "tool_results": tool_results,
        "tool_call_log": tool_call_log,
    }

    if new_stage:
        stage_history = list(state.get("stage_history", []))
        old_entry = next((e for e in stage_history if e.get("exited_at") is None), None)
        if old_entry:
            old_entry["exited_at"] = "now"
        stage_history.append({
            "stage": new_stage,
            "entered_at": "now",
            "exited_at": None,
        })
        updates["current_stage"] = new_stage
        updates["stage_history"] = stage_history

    return updates
