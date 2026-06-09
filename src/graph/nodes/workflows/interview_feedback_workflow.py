"""InterviewFeedbackWorkflow — get_interview_feedback → InterviewScoreNode."""
from graph.state import AgentState
from tools import get_tool_registry
from config.logging_setup import get_logger

logger = get_logger("graph.interview_feedback_workflow")


async def interview_feedback_workflow_node(state: AgentState) -> AgentState:
    registry = get_tool_registry()
    iid = state.get("interview_id", "int_default")

    result = await registry.execute("get_interview_feedback", interview_id=iid)

    logger.info(f"interview_feedback interview_id={iid}", extra={
        "event": "interview_feedback", "interview_id": iid,
    })

    return {
        "tool_results": {"get_interview_feedback": result.data},
        "tool_call_log": [{"tool": "get_interview_feedback", "result": result.data}],
    }
