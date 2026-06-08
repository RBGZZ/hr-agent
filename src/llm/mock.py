"""Mock LLM Provider 用于测试."""
from llm.base import ILLMProvider


MOCK_SCORE_RESULT = {
    "score": 82,
    "reasons": ["技能匹配度高", "有相关行业经验"],
    "highlights": ["曾在头部公司任职", "项目经验契合"],
    "concerns": ["跳槽频率略高"],
}

MOCK_MATCH_RESULT = {
    "match_score": 78,
    "dimension_scores": {"skill": 85, "experience": 72, "education": 80},
}

MOCK_SUMMARY = {
    "summary": "候选人对岗位表现出兴趣，HR已索要简历。",
    "key_points": ["候选人主动打招呼", "HR请求简历"],
}


class MockLLMProvider(ILLMProvider):
    async def chat(self, messages: list[dict], **kwargs) -> str:
        return "Mock response: 已收到您的请求。"

    async def score_candidate(
        self, resume: dict, jd: dict, stage: str, conversation: list[dict]
    ) -> dict:
        return dict(MOCK_SCORE_RESULT)

    async def match_jd(self, resume: dict, jd: dict) -> dict:
        return dict(MOCK_MATCH_RESULT)

    async def summarize_conversation(self, messages: list[dict]) -> dict:
        return dict(MOCK_SUMMARY)
