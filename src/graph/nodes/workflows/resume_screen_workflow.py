"""ResumeScreenWorkflow — get_resume + match_jd → ResumeScoreNode."""
from graph.state import AgentState
from tools import get_tool_registry
from tools.base import ToolCall
from config.logging_setup import get_logger

logger = get_logger("graph.resume_screen_workflow")


async def resume_screen_workflow_node(state: AgentState) -> AgentState:
    registry = get_tool_registry()
    cid = state.get("candidate_id", "")
    jd_id = state.get("active_jd_id", "jd_01")

    results = await registry.batch_execute([
        ToolCall("get_candidate_resume", {"candidate_id": cid}),
        ToolCall("match_jd", {"resume_id": cid, "jd_id": jd_id}),
    ])

    tool_log = [
        {"tool": "get_candidate_resume", "result": results[0].data},
        {"tool": "match_jd", "result": results[1].data},
    ]

    logger.info(f"resume_screened candidate={cid} jd={jd_id}", extra={
        "event": "resume_screened", "candidate_id": cid, "jd_id": jd_id,
    })

    return {
        "tool_results": {
            "get_candidate_resume": results[0].data,
            "match_jd": results[1].data,
        },
        "tool_call_log": tool_log,
    }
