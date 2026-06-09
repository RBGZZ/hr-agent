"""Tests for EntryNode, SceneRouterNode, Workflow Nodes."""
import pytest
from unittest.mock import AsyncMock, patch
from graph.state import AgentState
from graph.nodes.entry import entry_node
from graph.nodes.scene_router import scene_router_node
from graph.nodes.workflows.message_workflow import message_workflow_node
from graph.nodes.workflows.resume_screen_workflow import resume_screen_workflow_node
from graph.nodes.workflows.interview_invite_workflow import interview_invite_workflow_node
from graph.nodes.scores.resume_score import resume_score_node
from tools.base import ToolCall


class TestEntryNode:
    @pytest.mark.asyncio
    async def test_initializes_new_candidate(self):
        state: AgentState = {
            "candidate_id": "resume_01",
            "last_hr_input": "帮我看看张三的简历",
        }
        result = await entry_node(state)
        assert result.get("conversation") is not None
        assert "candidate_id" in state

    @pytest.mark.asyncio
    async def test_merges_hr_input_to_conversation(self):
        state: AgentState = {
            "candidate_id": "resume_01",
            "last_hr_input": "帮我看看张三的简历",
            "conversation": [{"role": "candidate", "content": "您好", "timestamp": "..."}],
        }
        result = await entry_node(state)
        assert len(result["conversation"]) >= 1
        assert result["conversation"][-1]["role"] == "hr"


class TestSceneRouterNode:
    @pytest.mark.asyncio
    async def test_recognizes_scene(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "resume_screening",
            "conversation": [{"role": "hr", "content": "帮我看看匹配度"}],
        }
        with patch("graph.nodes.scene_router._call_llm_route", new_callable=AsyncMock) as mock_r:
            mock_r.return_value = {"scene_type": "resume_screen", "confidence": 0.92, "intent": "hr_active", "reason": "HR要求匹配"}
            result = await scene_router_node(state)
        assert result["detected_scene"] == "resume_screen"
        assert result["scene_confidence"] == 0.92
        assert result["workflow_target"] == "resume_screen_workflow"

    @pytest.mark.asyncio
    async def test_low_confidence_flags_confirmation(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "communicating",
            "conversation": [{"role": "candidate", "content": "你们待遇怎么样"}],
        }
        with patch("graph.nodes.scene_router._call_llm_route", new_callable=AsyncMock) as mock_r:
            mock_r.return_value = {"scene_type": "salary_talk", "confidence": 0.55, "intent": "candidate_msg", "reason": ""}
            result = await scene_router_node(state)
        assert result["needs_hr_confirm"] is True
        assert result["workflow_target"] == "message_workflow"


class TestWorkflowNodes:
    @pytest.mark.asyncio
    async def test_message_workflow_calls_send(self):
        state: AgentState = {"candidate_id": "resume_01", "last_hr_input": "你好"}
        result = await message_workflow_node(state)
        assert "send_message" in result["tool_results"]

    @pytest.mark.asyncio
    async def test_resume_screen_workflow_checks_has_resume(self):
        state: AgentState = {"candidate_id": "resume_01", "active_jd_id": "jd_01", "has_resume": True}
        result = await resume_screen_workflow_node(state)
        assert "get_candidate_resume" in result["tool_results"]
        assert "match_jd" in result["tool_results"]

    @pytest.mark.asyncio
    async def test_resume_screen_workflow_asks_when_no_resume(self):
        state: AgentState = {"candidate_id": "resume_01", "has_resume": False}
        result = await resume_screen_workflow_node(state)
        assert "send_message" in result["tool_results"]
        assert "pending_response" in result

    @pytest.mark.asyncio
    async def test_interview_invite_migrates_stage(self):
        state: AgentState = {"candidate_id": "resume_01", "interview_time_slot": "2026-06-15T15:00", "interview_type": "online"}
        result = await interview_invite_workflow_node(state)
        assert "schedule_interview" in result["tool_results"]
        assert result.get("current_stage") == "tech_interview"
