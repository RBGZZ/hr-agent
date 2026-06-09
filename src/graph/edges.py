"""LangGraph 条件路由函数."""
from graph.state import AgentState

SCORE_TRIGGERS = {
    ("resume_screening", "resume_screen"),
    ("resume_received", "resume_screen"),
    ("hr_interview", "interview_feedback"),
}


def route_after_tools(state: AgentState) -> str:
    """ToolDispatcher → ScoreNode or ResponseNode."""
    stage = state.get("current_stage", "")
    scene = state.get("detected_scene", "")
    if (stage, scene) in SCORE_TRIGGERS:
        return "score"
    return "respond"


def route_after_response(state: AgentState) -> str:
    """ResponseNode → SceneRouter (continue) or End."""
    events = state.get("unprocessed_events", [])
    batch = state.get("batch_remaining", [])
    if events or batch:
        return "continue"
    return "end"
