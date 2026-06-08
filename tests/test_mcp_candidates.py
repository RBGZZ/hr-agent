"""Tests for candidate MCP tools."""
import pytest
from mcp_server.tools.candidates import (
    get_candidate_state, search_candidates, update_candidate_stage,
    add_candidate_tag, get_candidate_resume,
)


class TestGetCandidateState:
    def test_returns_mock_state(self):
        result = get_candidate_state(candidate_id="c001")
        assert result["candidate_id"] == "c001"
        assert result["name"] == "张三"
        assert result["stage"] == "screening"
        assert isinstance(result["tags"], list)
        assert isinstance(result["stage_history"], list)

    def test_different_candidate_returns_different_data(self):
        r1 = get_candidate_state("c001")
        r2 = get_candidate_state("c002")
        assert r1["name"] != r2["name"]


class TestSearchCandidates:
    def test_search_by_stage(self):
        result = search_candidates(filters={"stage": "screening"})
        assert isinstance(result, list)
        assert len(result) > 0
        for c in result:
            assert "candidate_id" in c
            assert "name" in c

    def test_search_empty_result(self):
        result = search_candidates(filters={"stage": "nonexistent"})
        assert result == []


class TestUpdateCandidateStage:
    def test_update_success(self):
        result = update_candidate_stage("c001", "interviewed")
        assert result["success"] is True
        assert result["old_stage"] == "screening"
        assert result["new_stage"] == "interviewed"

    def test_same_stage_noop(self):
        result = update_candidate_stage("c002", "communicating")
        assert result["success"] is True
        assert result["old_stage"] == result["new_stage"]


class TestAddCandidateTag:
    def test_add_tag_success(self):
        result = add_candidate_tag("c001", "java")
        assert result["success"] is True
        assert "java" in result["tags"]


class TestGetCandidateResume:
    def test_returns_resume(self):
        result = get_candidate_resume("c001")
        assert "resume_text" in result
        assert "parsed" in result
        assert "education" in result["parsed"]
        assert "experience" in result["parsed"]
        assert "skills" in result["parsed"]
