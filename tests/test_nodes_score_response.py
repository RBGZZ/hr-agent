"""Tests for ScoreNode, ResponseNode, EndNode."""
import pytest
from unittest.mock import AsyncMock, patch
from graph.state import AgentState
from graph.nodes.score import score_node
from graph.nodes.response import response_node
from graph.nodes.end import end_node


class TestScoreNode:
    @pytest.mark.asyncio
    async def test_screening_triggers_scoring(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "resume_screening",
            "detected_scene": "resume_screen",
            "tool_results": {
                "get_candidate_resume": {"parsed": {"skills": ["Java"]}},
            },
            "scores": {},
        }

        with patch("graph.nodes.score.get_llm_provider") as mock_get:
            mock_provider = AsyncMock()
            mock_provider.score_candidate = AsyncMock(return_value={
                "score": 82, "reasons": [], "highlights": [], "concerns": []
            })
            mock_get.return_value = mock_provider

            result = await score_node(state)

        assert "resume_screening" in result["scores"]
        assert result["scores"]["resume_screening"]["score"] == 82

    @pytest.mark.asyncio
    async def test_non_scoring_stage_skips(self):
        state: AgentState = {
            "current_stage": "communicating",
            "detected_scene": "general_chat",
            "scores": {},
        }
        result = await score_node(state)
        assert result["scores"] == {}


class TestResponseNode:
    @pytest.mark.asyncio
    async def test_generates_response(self):
        state: AgentState = {
            "candidate_name": "张三",
            "current_stage": "resume_screening",
            "detected_scene": "resume_screen",
            "scores": {"resume_screening": {"score": 82}},
            "tool_results": {"get_candidate_resume": {}},
            "needs_hr_confirm": False,
        }

        with patch("graph.nodes.response.get_llm_provider") as mock_get:
            mock_provider = AsyncMock()
            mock_provider.generate_response = AsyncMock(return_value="张三的匹配度：82分")
            mock_get.return_value = mock_provider

            result = await response_node(state)

        assert len(result["pending_response"]) > 0

    @pytest.mark.asyncio
    async def test_low_confidence_adds_warning(self):
        state: AgentState = {
            "candidate_name": "张三",
            "current_stage": "communicating",
            "detected_scene": "salary_talk",
            "scores": {},
            "tool_results": {},
            "needs_hr_confirm": True,
        }

        with patch("graph.nodes.response.get_llm_provider") as mock_get:
            mock_provider = AsyncMock()
            mock_provider.generate_response = AsyncMock(return_value="关于薪资...")
            mock_get.return_value = mock_provider

            result = await response_node(state)

        assert "⚠" in result["pending_response"] or "不确定" in result["pending_response"]


class TestEndNode:
    @pytest.mark.asyncio
    async def test_persists_and_returns(self):
        state: AgentState = {
            "pending_response": "最终回复",
            "candidate_id": "c001",
            "tool_call_log": [],
        }

        result = await end_node(state)
        assert result["pending_response"] == "最终回复"
        assert result["action_summary"] != ""
