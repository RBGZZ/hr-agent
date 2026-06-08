"""LLM Provider 抽象基类."""
from abc import ABC, abstractmethod


class ILLMProvider(ABC):
    @abstractmethod
    async def chat(self, messages: list[dict], **kwargs) -> str:
        """通用对话."""

    @abstractmethod
    async def score_candidate(
        self,
        resume: dict,
        jd: dict,
        stage: str,
        conversation: list[dict]
    ) -> dict:
        """多阶段候选人评分.

        Returns:
            {"score": int, "reasons": list[str],
             "highlights": list[str], "concerns": list[str]}
        """

    @abstractmethod
    async def match_jd(self, resume: dict, jd: dict) -> dict:
        """JD 匹配度分析.

        Returns:
            {"match_score": int, "dimension_scores": dict}
        """

    @abstractmethod
    async def summarize_conversation(self, messages: list[dict]) -> dict:
        """对话摘要.

        Returns:
            {"summary": str, "key_points": list[str]}
        """
