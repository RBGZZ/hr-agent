"""LangGraph conditional routing — V2 workflow architecture."""
from graph.state import AgentState


def route_scene_to_workflow(state: AgentState) -> str:
    """SceneRouter → target workflow node."""
    return state.get("workflow_target", "message_workflow")
