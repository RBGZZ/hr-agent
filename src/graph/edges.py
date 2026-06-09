"""LangGraph conditional routing functions — V2 workflow architecture."""
from graph.state import AgentState


def route_scene_to_workflow(state: AgentState) -> str:
    """SceneRouter → target workflow node."""
    return state.get("workflow_target", "message_workflow")


def route_after_resume_score(state: AgentState) -> str:
    """ResumeScore → interview_sim or eliminated."""
    scores = state.get("scores", {})
    resume_score = scores.get("resume", {}).get("score", 0)
    if resume_score < 60:
        return "response"
    return "interview_sim"


def route_after_interview_score(state: AgentState) -> str:
    """InterviewScore → continue / eliminated / offer."""
    if state.get("interview_skipped"):
        return "response"
    scores = state.get("scores", {})
    stage = state.get("current_stage", "")
    interview_score = scores.get(stage, {}).get("score", 0)
    if interview_score < 60:
        return "response"
    if stage == "hr_interview":
        return "offer"
    return "continue"
