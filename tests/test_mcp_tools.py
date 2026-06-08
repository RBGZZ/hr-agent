"""Tests for communication, resume, interview, pipeline MCP tools."""
import pytest
from mcp_server.tools.communication import (
    send_message, get_conversation_history, send_greeting,
)
from mcp_server.tools.resume import parse_resume, match_jd, save_score
from mcp_server.tools.interview import (
    schedule_interview, get_interview_feedback, cancel_interview,
)
from mcp_server.tools.pipeline import (
    get_pipeline_stats, get_stage_history, get_upcoming_interviews,
)


class TestCommunication:
    def test_send_message(self):
        result = send_message("c001", "您好，收到您的简历了")
        assert result["status"] == "sent"
        assert "message_id" in result

    def test_get_conversation_history(self):
        result = get_conversation_history("c001", limit=10)
        assert isinstance(result, list)
        assert len(result) <= 10
        for msg in result:
            assert "role" in msg
            assert "content" in msg
            assert "timestamp" in msg

    def test_send_greeting(self):
        result = send_greeting("c002")
        assert result["status"] == "sent"
        assert "message_id" in result


class TestResume:
    def test_parse_resume(self):
        result = parse_resume("张三，5年Java开发...")
        assert "education" in result
        assert "experience" in result
        assert "skills" in result

    def test_match_jd(self):
        result = match_jd("c001", "jd_001")
        assert "overall_score" in result
        assert "dimensions" in result
        assert 0 <= result["overall_score"] <= 100

    def test_save_score(self):
        result = save_score("c001", "screening", {"score": 82})
        assert "score_id" in result
        assert "saved_at" in result


class TestInterview:
    def test_schedule_interview(self):
        result = schedule_interview("c001", "2026-06-15T15:00", "online")
        assert result["status"] == "scheduled"
        assert "interview_id" in result

    def test_get_interview_feedback(self):
        result = get_interview_feedback("int_001")
        assert "feedback_text" in result
        assert "ratings" in result

    def test_cancel_interview(self):
        result = cancel_interview("int_001", "时间冲突")
        assert result["success"] is True


class TestPipeline:
    def test_get_pipeline_stats(self):
        result = get_pipeline_stats("hr_001")
        assert "total" in result
        assert "by_stage" in result

    def test_get_stage_history(self):
        result = get_stage_history("c001")
        assert isinstance(result, list)
        for entry in result:
            assert "stage" in entry

    def test_get_upcoming_interviews(self):
        result = get_upcoming_interviews("hr_001", "this_week")
        assert isinstance(result, list)
