"""IJudge — abstract interface for LLM-based response evaluation."""
from abc import ABC, abstractmethod
from judge.verdict import JudgeVerdict


class IJudge(ABC):
    """Abstract judge for evaluating LLM outputs."""

    @abstractmethod
    async def evaluate_response(
        self, response: str, scene: str, stage: str,
        candidate_name: str, rubric: dict,
    ) -> JudgeVerdict:
        """Evaluate a generate_response output."""
        ...

    @abstractmethod
    async def evaluate_scene_route(
        self, route_result: dict, stage: str,
        conversation: list[dict], expected_scene: str | None = None,
    ) -> JudgeVerdict:
        """Evaluate a route_scene output."""
        ...

    @abstractmethod
    async def evaluate_score(
        self, score_result: dict, resume: dict, jd: dict, stage: str,
        expected_range: tuple[int, int] | None = None,
    ) -> JudgeVerdict:
        """Evaluate a score_candidate output."""
        ...
