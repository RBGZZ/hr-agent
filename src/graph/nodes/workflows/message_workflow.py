"""MessageWorkflow — 纯消息回复场景 (19 combinations)."""
from graph.state import AgentState
from tools import get_tool_registry
from config.logging_setup import get_logger

logger = get_logger("graph.message_workflow")


async def message_workflow_node(state: AgentState) -> AgentState:
    cid = state.get("candidate_id", "")

    # If the candidate is the one who just messaged, the HR reply is produced by
    # response_node — don't echo their words back out as an HR send. Only the
    # HR-active persona (e.g. CLI) sends an outbound message here.
    if state.get("intent") == "candidate_msg":
        return {}

    registry = get_tool_registry()
    content = state.get("last_hr_input", "")
    result = await registry.execute("send_message", candidate_id=cid, content=content)

    logger.info(f"message_sent candidate={cid}", extra={
        "event": "message_sent", "candidate_id": cid,
    })

    return {
        "tool_results": {"send_message": result.data},
        "tool_call_log": [{"tool": "send_message", "result": result.data}],
    }
