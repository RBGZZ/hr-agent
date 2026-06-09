"""InterviewInviteWorkflow — schedule_interview with dynamic params."""
from graph.state import AgentState
from tools import get_tool_registry
from tools.datastore import get_store
from config.logging_setup import get_logger

logger = get_logger("graph.interview_invite_workflow")


async def interview_invite_workflow_node(state: AgentState) -> AgentState:
    registry = get_tool_registry()
    cid = state.get("candidate_id", "")
    time_slot = state.get("interview_time_slot", "2026-06-15T15:00")
    itype = state.get("interview_type", "online")

    result = await registry.execute("schedule_interview",
                                     candidate_id=cid, time_slot=time_slot, interview_type=itype)

    new_stage = None
    if result.data.get("status") == "scheduled":
        new_stage = state.get("interview_type") == "hr" and "hr_interview" or "tech_interview"

    logger.info(f"interview_scheduled candidate={cid} time={time_slot}", extra={
        "event": "interview_scheduled", "candidate_id": cid, "time_slot": time_slot,
    })

    updates: AgentState = {
        "tool_results": {"schedule_interview": result.data},
        "tool_call_log": [{"tool": "schedule_interview", "result": result.data}],
        "interview_id": result.data.get("interview_id", ""),
    }
    if new_stage:
        updates["current_stage"] = new_stage
        get_store().set_stage(cid, new_stage)
    return updates
