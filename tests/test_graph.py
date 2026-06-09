"""Tests for Graph edges and assembly."""
from graph.edges import route_after_tools, route_after_response
from graph.state import AgentState


class TestRouteAfterTools:
    def test_screening_resume_screen_routes_to_score(self):
        state: AgentState = {
            "current_stage": "resume_screening",
            "detected_scene": "resume_screen",
        }
        assert route_after_tools(state) == "score"

    def test_communicating_chat_routes_to_response(self):
        state: AgentState = {
            "current_stage": "communicating",
            "detected_scene": "general_chat",
        }
        assert route_after_tools(state) == "respond"

    def test_interviewed_feedback_routes_to_score(self):
        state: AgentState = {
            "current_stage": "hr_interview",
            "detected_scene": "interview_feedback",
        }
        assert route_after_tools(state) == "score"


class TestRouteAfterResponse:
    def test_no_events_ends(self):
        state: AgentState = {"unprocessed_events": [], "batch_remaining": []}
        assert route_after_response(state) == "end"

    def test_unprocessed_events_continues(self):
        state: AgentState = {
            "unprocessed_events": [{"type": "new_message"}],
            "batch_remaining": [],
        }
        assert route_after_response(state) == "continue"

    def test_batch_remaining_continues(self):
        state: AgentState = {
            "unprocessed_events": [],
            "batch_remaining": ["c002"],
        }
        assert route_after_response(state) == "continue"
