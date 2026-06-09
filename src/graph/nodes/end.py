"""EndNode — 持久化和返回."""
from graph.state import AgentState
from datetime import datetime, timezone
from config.logging_setup import get_logger

logger = get_logger("graph.end")


async def end_node(state: AgentState) -> AgentState:
    summary = (
        state.get("action_summary", "")
        + f" | Completed at {datetime.now(timezone.utc).isoformat()}"
    )

    logger.info(
        f"run_completed candidate={state.get('candidate_id', '')}",
        extra={
            "event": "run_completed",
            "candidate_id": state.get("candidate_id", ""),
            "action_summary": summary,
        },
    )

    return {
        "pending_response": state.get("pending_response", ""),
        "action_summary": summary,
    }
