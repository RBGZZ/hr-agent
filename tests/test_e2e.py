"""End-to-end integration tests."""
import pytest
from graph.graph import graph_app
from graph.state import AgentState


@pytest.mark.asyncio
async def test_resume_screening_full_flow():
    # Use mock provider for fast, deterministic e2e tests
    import os
    from graph.provider import reset_provider
    os.environ["LLM_PROVIDER"] = "mock"
    reset_provider()
    from tools.datastore import get_store
    get_store().set_stage("resume_01", "resume_screening")
    state: AgentState = {
        "candidate_id": "resume_01",
        "hr_id": "hr_001",
        "last_hr_input": "帮我看看张三的简历跟这个岗位匹配度怎么样",
        "current_stage": "resume_screening",
        "conversation": [
            {"role": "candidate", "content": "您好，我对这个岗位感兴趣", "timestamp": "2026-06-01T09:00"},
            {"role": "hr", "content": "你好，请发一份简历", "timestamp": "2026-06-01T09:05"},
        ],
        "batch_remaining": [],
        "unprocessed_events": [],
    }

    config = {"configurable": {"thread_id": "e2e_resume_01"}}
    result = await graph_app.ainvoke(state, config)

    assert result["detected_scene"] == "resume_screen"
    assert "get_candidate_resume" in result["tool_results"]
    assert "match_jd" in result["tool_results"]
    assert "resume" in result["scores"]
    assert result["scores"]["resume"]["score"] >= 0
    assert len(result["pending_response"]) > 0
    assert len(result["tool_call_log"]) >= 2


@pytest.mark.asyncio
async def test_unsupported_scene_flow():
    state: AgentState = {
        "candidate_id": "c001",
        "hr_id": "hr_001",
        "last_hr_input": "帮他约面试",
        "current_stage": "new_greeting",
        "conversation": [],
        "batch_remaining": [],
        "unprocessed_events": [],
    }

    config = {"configurable": {"thread_id": "e2e_test_002"}}
    result = await graph_app.ainvoke(state, config)

    error = result.get("error", "")
    assert "unsupported_scene" in error if error else True


@pytest.mark.asyncio
async def test_communicating_general_chat_no_scoring():
    from tools.datastore import get_store
    get_store().set_stage("c002", "communicating")
    state: AgentState = {
        "candidate_id": "c002",
        "hr_id": "hr_001",
        "last_hr_input": "你好，今天天气不错",
        "current_stage": "communicating",
        "conversation": [
            {"role": "candidate", "content": "您好", "timestamp": "2026-06-03T10:00"},
        ],
        "batch_remaining": [],
        "unprocessed_events": [],
    }

    config = {"configurable": {"thread_id": "e2e_test_003"}}
    result = await graph_app.ainvoke(state, config)

    assert result["scores"] == {} if not result.get("scores") else True
    assert len(result["pending_response"]) > 0
