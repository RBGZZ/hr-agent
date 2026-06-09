"""Pipeline tools — @tool decorator registration."""
from tools import tool
from tools.base import ToolResult


@tool(name="get_pipeline_stats", description="获取流程统计", tags=["pipeline", "read"])
async def get_pipeline_stats(hr_id: str, filters: dict | None = None) -> ToolResult:
    return ToolResult.ok({
        "hr_id": hr_id, "total": 50,
        "by_stage": {"new_greeting": 15, "communicating": 12, "resume_received": 8,
                      "resume_screening": 6, "tech_interview": 4, "hr_interview": 3,
                      "offer_pending": 1, "eliminated": 1},
    }, summary="50 candidates in pipeline")


@tool(name="get_stage_history", description="获取阶段历史", tags=["pipeline", "read"])
async def get_stage_history(candidate_id: str) -> ToolResult:
    return ToolResult.ok({"history": [
        {"stage": "new_greeting", "entered_at": "2026-05-20T10:00", "exited_at": "2026-05-21T14:00"},
        {"stage": "communicating", "entered_at": "2026-05-21T14:00", "exited_at": None},
    ]}, summary="2 stage transitions")


@tool(name="get_upcoming_interviews", description="获取近期面试", tags=["pipeline", "read"])
async def get_upcoming_interviews(hr_id: str, date_range: str = "this_week") -> ToolResult:
    return ToolResult.ok({"interviews": [
        {"interview_id": "int_001", "candidate_name": "张三", "time": "2026-06-10T15:00", "type": "online"},
        {"interview_id": "int_002", "candidate_name": "王五", "time": "2026-06-11T10:00", "type": "onsite"},
    ]}, summary="2 upcoming")
