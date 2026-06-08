"""EndNode — 持久化和返回."""
from graph.state import AgentState
from datetime import datetime, timezone


async def end_node(state: AgentState) -> AgentState:
    return {
        "pending_response": state.get("pending_response", ""),
        "action_summary": (
            state.get("action_summary", "")
            + f" | Completed at {datetime.now(timezone.utc).isoformat()}"
        ),
    }
