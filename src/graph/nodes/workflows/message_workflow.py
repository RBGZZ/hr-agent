"""MessageWorkflow — 纯消息回复场景 (19 combinations)."""
from graph.state import AgentState
from tools import get_tool_registry
from config.logging_setup import get_logger

logger = get_logger("graph.message_workflow")


async def message_workflow_node(state: AgentState) -> AgentState:
    registry = get_tool_registry()
    cid = state.get("candidate_id", "")
    content = state.get("last_hr_input", "")

    result = await registry.execute("send_message", candidate_id=cid, content=content)

    logger.info(f"message_sent candidate={cid}", extra={
        "event": "message_sent", "candidate_id": cid,
    })

    return {
        "tool_results": {"send_message": result.data},
        "tool_call_log": [{"tool": "send_message", "result": result.data}],
    }
