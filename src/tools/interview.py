"""Interview tools — @tool decorator registration."""
import uuid
from tools import tool
from tools.base import ToolResult


@tool(name="schedule_interview", description="安排面试", tags=["interview", "write"])
async def schedule_interview(candidate_id: str, time_slot: str, interview_type: str = "online") -> ToolResult:
    return ToolResult.ok({
        "interview_id": f"int_{uuid.uuid4().hex[:6]}",
        "candidate_id": candidate_id,
        "time_slot": time_slot,
        "type": interview_type,
        "status": "scheduled",
    }, summary=f"scheduled {interview_type} @ {time_slot}")


@tool(name="get_interview_feedback", description="获取面试反馈", tags=["interview", "read"])
async def get_interview_feedback(interview_id: str, candidate_id: str = "") -> ToolResult:
    return ToolResult.ok({
        "candidate_id": candidate_id,
        "interview_id": interview_id,
        "feedback_text": "候选人技术基础扎实，沟通表达清晰，团队协作经验丰富。",
        "ratings": {"communication": 4, "technical": 4, "overall": 4},
    }, summary="feedback loaded")


@tool(name="cancel_interview", description="取消面试", tags=["interview", "write"])
async def cancel_interview(interview_id: str, reason: str) -> ToolResult:
    return ToolResult.ok({"success": True, "interview_id": interview_id, "reason": reason},
                         summary="interview cancelled")
