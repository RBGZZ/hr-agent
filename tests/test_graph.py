"""Tests for Graph edges — V2 simplified routing."""
from graph.edges import route_scene_to_workflow
from graph.state import AgentState


class TestRouteSceneToWorkflow:
    def test_resume_screen_routes_to_workflow(self):
        state: AgentState = {"workflow_target": "resume_screen_workflow"}
        assert route_scene_to_workflow(state) == "resume_screen_workflow"

    def test_greeting_routes_to_message_workflow(self):
        state: AgentState = {"workflow_target": "message_workflow"}
        assert route_scene_to_workflow(state) == "message_workflow"

    def test_default_falls_back_to_message(self):
        state: AgentState = {}
        assert route_scene_to_workflow(state) == "message_workflow"

    def test_interview_sim_workflow_target(self):
        state: AgentState = {"workflow_target": "interview_sim_workflow"}
        assert route_scene_to_workflow(state) == "interview_sim_workflow"
