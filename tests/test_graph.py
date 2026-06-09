"""Tests for Graph edges — V2 routing."""
from graph.edges import route_scene_to_workflow, route_after_resume_score, route_after_interview_score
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


class TestRouteAfterResumeScore:
    def test_high_score_goes_to_interview(self):
        state: AgentState = {"scores": {"resume": {"score": 82}}}
        assert route_after_resume_score(state) == "interview_sim"

    def test_low_score_eliminated(self):
        state: AgentState = {"scores": {"resume": {"score": 45}}}
        assert route_after_resume_score(state) == "eliminated"


class TestRouteAfterInterviewScore:
    def test_low_score_eliminated(self):
        state: AgentState = {"scores": {"tech_interview": {"score": 30}}, "current_stage": "tech_interview"}
        assert route_after_interview_score(state) == "eliminated"

    def test_hr_pass_goes_to_offer(self):
        state: AgentState = {"scores": {"hr_interview": {"score": 75}}, "current_stage": "hr_interview"}
        assert route_after_interview_score(state) == "offer"

    def test_tech_pass_continues(self):
        state: AgentState = {"scores": {"tech_interview": {"score": 75}}, "current_stage": "tech_interview"}
        assert route_after_interview_score(state) == "continue"
