"""Resume tools — @tool decorator registration."""
import uuid
from datetime import datetime, timezone
from tools import tool
from tools.base import ToolResult


@tool(name="parse_resume", description="解析简历文本", tags=["resume", "read"])
async def parse_resume(resume_text: str) -> ToolResult:
    return ToolResult.ok({
        "education": [{"school": "某大学", "degree": "本科", "major": "计算机"}],
        "experience": [{"company": "某公司", "title": "工程师", "years": "3年"}],
        "skills": ["Python", "Java", "SQL"],
    }, summary="parsed resume")


@tool(name="match_jd", description="JD匹配分析", tags=["resume", "jd", "scoring"])
async def match_jd(resume_id: str, jd_id: str) -> ToolResult:
    return ToolResult.ok({
        "overall_score": 78,
        "dimensions": {"skill": 85, "experience": 72, "education": 80},
    }, summary=f"match_score=78 resume={resume_id} jd={jd_id}")


@tool(name="save_score", description="保存评分", tags=["resume", "write"])
async def save_score(candidate_id: str, stage: str, score_data: dict) -> ToolResult:
    return ToolResult.ok({
        "score_id": f"sc_{uuid.uuid4().hex[:6]}",
        "saved_at": datetime.now(timezone.utc).isoformat(),
    }, summary="score saved")
