"""Tests for Score nodes (V2), ResponseNode, EndNode."""
import pytest
from unittest.mock import AsyncMock, patch
from graph.state import AgentState
from graph.nodes.scores.resume_score import resume_score_node
from graph.nodes.scores.interview_score import interview_score_node
from graph.nodes.response import response_node
from graph.nodes.end import end_node


class TestResumeScore:
    @pytest.mark.asyncio
    async def test_resume_scoring_triggers(self):
        state: AgentState = {
            "current_stage": "resume_screening",
            "tool_results": {"get_candidate_resume": {"parsed": {"skills": ["Java"]}}},
            "scores": {},
        }
        with patch("graph.nodes.scores.resume_score.get_llm_provider") as mock_get:
            mock_provider = AsyncMock()
            mock_provider.score_candidate = AsyncMock(return_value={"score": 82, "reasons": [], "highlights": [], "concerns": []})
            mock_get.return_value = mock_provider
            result = await resume_score_node(state)
        assert "resume" in result["scores"]
        assert result["scores"]["resume"]["score"] == 82


class TestInterviewScore:
    @pytest.mark.asyncio
    async def test_interview_scoring(self):
        state: AgentState = {
            "current_stage": "tech_interview",
            "interview_transcript": [{"role": "assistant", "content": "What is Java?"}],
            "scores": {},
        }
        with patch("graph.nodes.scores.interview_score.get_llm_provider") as mock_get:
            mock_provider = AsyncMock()
            mock_provider.score_candidate = AsyncMock(return_value={"score": 75, "reasons": [], "highlights": [], "concerns": []})
            mock_get.return_value = mock_provider
            result = await interview_score_node(state)
        assert "tech_interview" in result["scores"]


class TestResponseNode:
    @pytest.mark.asyncio
    async def test_generates_response(self):
        state: AgentState = {
            "candidate_name": "张三", "current_stage": "resume_screening",
            "detected_scene": "resume_screen",
            "scores": {"resume": {"score": 82}}, "tool_results": {}, "needs_hr_confirm": False,
        }
        with patch("graph.nodes.response.get_llm_provider") as mock_get:
            mock_provider = AsyncMock()
            mock_provider.generate_response = AsyncMock(return_value="张三你好，你的简历匹配度82分")
            mock_get.return_value = mock_provider
            result = await response_node(state)
        assert len(result["pending_response"]) > 0

    @pytest.mark.asyncio
    async def test_low_confidence_adds_warning(self):
        state: AgentState = {
            "candidate_name": "张三", "current_stage": "communicating",
            "detected_scene": "salary_talk", "scores": {}, "tool_results": {},
            "needs_hr_confirm": True,
        }
        with patch("graph.nodes.response.get_llm_provider") as mock_get:
            mock_provider = AsyncMock()
            mock_provider.generate_response = AsyncMock(return_value="关于薪资...")
            mock_get.return_value = mock_provider
            result = await response_node(state)
        assert "[!!]" in result["pending_response"] or "不确定" in result["pending_response"]


class TestEndNode:
    @pytest.mark.asyncio
    async def test_persists_and_returns(self):
        state: AgentState = {"pending_response": "最终回复", "tool_call_log": []}
        result = await end_node(state)
        assert result["pending_response"] == "最终回复"
        assert result["action_summary"] != ""
