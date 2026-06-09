"""Tests for AgentState, Stage, SceneType, IntentType."""
import pytest
from graph.state import AgentState, Stage, SceneType, IntentType


class TestStage:
    def test_all_stages_defined(self):
        expected = [
            "new_greeting", "communicating", "resume_received",
            "resume_screening", "tech_interview", "hr_interview",
            "offer_pending", "eliminated",
        ]
        for s in expected:
            assert Stage(s) is not None

    def test_stage_count(self):
        assert len(Stage) == 8


class TestSceneType:
    def test_all_scenes_defined(self):
        expected = [
            "greeting", "salary_talk", "ask_resume",
            "resume_screen", "interview_invite", "interview_feedback",
            "follow_up", "objection_handle", "info_query", "general_chat",
        ]
        for s in expected:
            assert SceneType(s) is not None

    def test_scene_count(self):
        assert len(SceneType) == 10


class TestIntentType:
    def test_all_intents_defined(self):
        expected = ["hr_active", "candidate_msg", "system_event"]
        for i in expected:
            assert IntentType(i) is not None

    def test_intent_count(self):
        assert len(IntentType) == 3


class TestAgentState:
    def test_default_state_construction(self):
        state = AgentState()
        # TypedDict(total=False) — keys not set are absent, use .get()
        assert state.get("candidate_id", "") == ""
        assert state.get("current_stage", "new_greeting") == "new_greeting"
        assert state.get("conversation", []) == []
        assert state.get("detected_scene", "") == ""
        assert state.get("scene_confidence", 0.0) == 0.0
        assert state.get("tool_results", {}) == {}
        assert state.get("scores", {}) == {}

    def test_state_with_values(self):
        state = AgentState(
            candidate_id="c001",
            candidate_name="张三",
            current_stage="resume_screening",
            detected_scene="resume_screen",
            scene_confidence=0.92,
        )
        assert state["candidate_id"] == "c001"
        assert state["candidate_name"] == "张三"
        assert state["current_stage"] == "resume_screening"
