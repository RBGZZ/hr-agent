"""简历操作 MCP 工具 (Mock 实现)."""
import uuid
from datetime import datetime, timezone


def parse_resume(resume_text: str) -> dict:
    return {
        "education": [{"school": "某大学", "degree": "本科", "major": "计算机"}],
        "experience": [{"company": "某公司", "title": "工程师", "years": "3年"}],
        "skills": ["Python", "Java", "SQL"],
    }


def match_jd(resume_id: str, jd_id: str) -> dict:
    return {
        "overall_score": 78,
        "dimensions": {"skill": 85, "experience": 72, "education": 80},
    }


def save_score(candidate_id: str, stage: str, score_data: dict) -> dict:
    score_id = f"sc_{uuid.uuid4().hex[:6]}"
    return {"score_id": score_id, "saved_at": datetime.now(timezone.utc).isoformat()}
