"""面试操作 MCP 工具 (Mock 实现)."""
import uuid


def schedule_interview(candidate_id: str, time_slot: str, interview_type: str = "online") -> dict:
    return {
        "interview_id": f"int_{uuid.uuid4().hex[:6]}",
        "candidate_id": candidate_id,
        "time_slot": time_slot,
        "type": interview_type,
        "status": "scheduled",
    }


def get_interview_feedback(interview_id: str) -> dict:
    return {
        "interview_id": interview_id,
        "feedback_text": "候选人技术基础扎实，沟通表达清晰，团队协作经验丰富。",
        "ratings": {"communication": 4, "technical": 4, "overall": 4},
    }


def cancel_interview(interview_id: str, reason: str) -> dict:
    return {"success": True, "interview_id": interview_id, "reason": reason}
