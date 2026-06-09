"""EntryNode — 会话初始化和上下文加载."""
from graph.state import AgentState
from config.logging_setup import get_logger

logger = get_logger("graph.entry")


async def entry_node(state: AgentState) -> AgentState:
    updates: AgentState = {}

    if "conversation" not in state or not state.get("conversation"):
        updates["conversation"] = []

    if "hr_id" not in state:
        updates["hr_id"] = "hr_default"

    if "current_stage" not in state:
        updates["current_stage"] = "new_greeting"

    if "stage_history" not in state:
        updates["stage_history"] = []

    if "tags" not in state:
        updates["tags"] = []

    if "tool_results" not in state:
        updates["tool_results"] = {}

    if "tool_call_log" not in state:
        updates["tool_call_log"] = []

    if "scores" not in state:
        updates["scores"] = {}

    if "error" not in state:
        updates["error"] = None

    last_input = state.get("last_hr_input", "")
    if last_input:
        conversation = list(state.get("conversation", []))
        conversation.append({
            "role": "hr",
            "content": last_input,
            "timestamp": "now",
        })
        updates["conversation"] = conversation

    stage = updates.get("current_stage") or state.get("current_stage", "new_greeting")
    conv = updates.get("conversation") or state.get("conversation", [])
    logger.info("entry_node", extra={
        "event": "entry",
        "candidate_id": state.get("candidate_id", ""),
        "stage": str(stage),
        "conv_len": len(conv) if isinstance(conv, list) else 0,
    })

    return updates
