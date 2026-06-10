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


@tool(name="save_score", description="保存候选人评分到数据存储", tags=["resume", "write"])
async def save_score(candidate_id: str, stage: str, score_data: dict) -> ToolResult:
    store = get_store()
    store.save_score(candidate_id, stage, score_data)
    score = score_data.get("score", 0)
    return ToolResult.ok(
        {"candidate_id": candidate_id, "stage": stage, "score": score},
        summary=f"score={score} saved for {stage}")
