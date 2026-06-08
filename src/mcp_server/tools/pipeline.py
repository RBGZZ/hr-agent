"""流程操作 MCP 工具 (Mock 实现)."""


def get_pipeline_stats(hr_id: str, filters: dict | None = None) -> dict:
    return {
        "hr_id": hr_id,
        "total": 50,
        "by_stage": {
            "new_greeting": 15,
            "communicating": 12,
            "resume_sent": 8,
            "screening": 6,
            "pending_interview": 4,
            "interviewed": 3,
            "offer_pending": 1,
            "eliminated": 1,
        },
    }


def get_stage_history(candidate_id: str) -> list[dict]:
    return [
        {"stage": "new_greeting", "entered_at": "2026-05-20T10:00", "exited_at": "2026-05-21T14:00"},
        {"stage": "communicating", "entered_at": "2026-05-21T14:00", "exited_at": "2026-05-25T09:00"},
        {"stage": "resume_sent", "entered_at": "2026-05-25T09:00", "exited_at": "2026-05-26T11:00"},
        {"stage": "screening", "entered_at": "2026-05-26T11:00", "exited_at": None},
    ]


def get_upcoming_interviews(hr_id: str, date_range: str = "this_week") -> list[dict]:
    return [
        {"interview_id": "int_001", "candidate_name": "张三", "time": "2026-06-10T15:00", "type": "online"},
        {"interview_id": "int_002", "candidate_name": "王五", "time": "2026-06-11T10:00", "type": "onsite"},
    ]
