"""Mock LLM Provider 用于测试 —— 所有方法返回固定 Mock 数据（不使用规则匹配）."""
import json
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

MOCK_SCENE_ROUTE = {
    "scene_type": "general_chat",
    "confidence": 0.5,
    "intent": "candidate_msg",
    "reason": "mock: default scene",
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

    async def route_scene(self, stage: str, conversation: list[dict]) -> dict:
        """场景识别 — Mock 返回默认场景（替换关键词规则兜底）."""
        # 根据 stage 给出合理的 mock 场景
        stage_scene_map = {
            "new_greeting": {"scene_type": "greeting", "confidence": 0.5, "intent": "candidate_msg"},
            "resume_received": {"scene_type": "resume_screen", "confidence": 0.5, "intent": "hr_active"},
            "resume_screening": {"scene_type": "resume_screen", "confidence": 0.5, "intent": "hr_active"},
            "hr_interview": {"scene_type": "interview_feedback", "confidence": 0.5, "intent": "hr_active"},
            "tech_interview": {"scene_type": "interview_invite", "confidence": 0.5, "intent": "hr_active"},
        }
        result = stage_scene_map.get(stage, dict(MOCK_SCENE_ROUTE))
        result["reason"] = f"mock: stage={stage}"
        return result

    async def generate_response(
        self,
        scene: str,
        candidate_name: str,
        stage: str,
        tool_results: dict,
        scores: dict,
        template: str,
        conversation: list[dict] | None = None,
    ) -> str:
        """回复生成 — Mock 返回示例回复."""
        return f"Mock response: 针对场景 [{scene}] 的自动回复。"

    async def tool_use(self, messages: list[dict], tools: list[str]) -> dict:
        """确定性 Mock：不调工具，直接收尾（供无 key 的 dev / 测试）."""
        return {"type": "finish", "outcome": "stay",
                "reply": "Mock response: 已处理本轮。", "audience": "candidate"}
