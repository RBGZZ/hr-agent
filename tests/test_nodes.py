"""Tests for EntryNode, SceneRouterNode, ToolDispatcherNode."""
import pytest
from unittest.mock import AsyncMock, patch
from graph.state import AgentState
from graph.nodes.entry import entry_node
from graph.nodes.scene_router import scene_router_node
from graph.nodes.tool_dispatcher import tool_dispatcher_node


class TestEntryNode:
    @pytest.mark.asyncio
    async def test_initializes_new_candidate(self):
        state: AgentState = {
            "candidate_id": "c001",
            "last_hr_input": "帮我看看张三的简历",
        }
        result = await entry_node(state)
        assert result.get("conversation") is not None
        assert "candidate_id" in state

    @pytest.mark.asyncio
    async def test_merges_hr_input_to_conversation(self):
        state: AgentState = {
            "candidate_id": "c001",
            "last_hr_input": "帮我看看张三的简历",
            "conversation": [
                {"role": "candidate", "content": "您好", "timestamp": "..."}
            ],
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
            "conversation": [
                {"role": "hr", "content": "帮我看看匹配度"}
            ],
        }

        with patch("graph.nodes.scene_router._call_llm_route", new_callable=AsyncMock) as mock_r:
            mock_r.return_value = {
                "scene_type": "resume_screen", "confidence": 0.92,
                "intent": "hr_active", "reason": "HR要求匹配"
            }
            result = await scene_router_node(state)

        assert result["detected_scene"] == "resume_screen"
        assert result["scene_confidence"] == 0.92
        assert result["needs_hr_confirm"] is False

    @pytest.mark.asyncio
    async def test_low_confidence_flags_confirmation(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "communicating",
            "conversation": [
                {"role": "candidate", "content": "你们待遇怎么样"}
            ],
        }

        with patch("graph.nodes.scene_router._call_llm_route", new_callable=AsyncMock) as mock_r:
            mock_r.return_value = {
                "scene_type": "salary_talk", "confidence": 0.55,
                "intent": "candidate_msg", "reason": ""
            }
            result = await scene_router_node(state)

        assert result["needs_hr_confirm"] is True


class TestToolDispatcherNode:
    @pytest.mark.asyncio
    async def test_dispatches_tools_for_valid_scene(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "resume_screening",
            "detected_scene": "resume_screen",
            "tool_results": {},
            "tool_call_log": [],
        }

        with patch("graph.nodes.tool_dispatcher._call_mcp_tool", new_callable=AsyncMock) as mock_call:
            mock_call.side_effect = [
                {"resume_text": "张三的简历", "parsed": {}},
                {"overall_score": 78, "dimensions": {}},
            ]
            result = await tool_dispatcher_node(state)

        assert "get_candidate_resume" in result["tool_results"]
        assert "match_jd" in result["tool_results"]
        assert len(result["tool_call_log"]) == 2

    @pytest.mark.asyncio
    async def test_unsupported_scene_returns_empty(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "new_greeting",
            "detected_scene": "resume_screen",
            "tool_results": {},
            "tool_call_log": [],
        }

        result = await tool_dispatcher_node(state)
        assert "unsupported_scene" in (result.get("error") or "")

    @pytest.mark.asyncio
    async def test_interview_schedule_triggers_migration(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "resume_screening",
            "stage_history": [],
            "detected_scene": "interview_invite",
            "tool_results": {},
            "tool_call_log": [],
        }

        with patch("graph.nodes.tool_dispatcher._call_mcp_tool", new_callable=AsyncMock) as mock_call:
            mock_call.return_value = {
                "interview_id": "int_001", "status": "scheduled",
            }
            result = await tool_dispatcher_node(state)

        assert result["current_stage"] == "tech_interview"
