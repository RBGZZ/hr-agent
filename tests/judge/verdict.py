"""JudgeVerdict — structured evaluation result from LLM Judge."""
from dataclasses import dataclass, field


@dataclass
class DimensionResult:
    """Single dimension evaluation result."""
    pass_: bool
    reason: str = ""


@dataclass
class JudgeVerdict:
    """Complete judge evaluation result.

    Attributes:
        verdict: "pass", "fail", or "borderline"
        score: 0-100 overall score
        dimensions: dict of dimension name → DimensionResult
        issues: list of specific problems found
        suggestions: list of improvement suggestions
    """
    verdict: str  # "pass" | "fail" | "borderline"
    score: int
    dimensions: dict[str, DimensionResult] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)

    @property
    def dimensions_pass_rate(self) -> float:
        if not self.dimensions:
            return 0.0
        passed = sum(1 for d in self.dimensions.values() if d.pass_)
        return passed / len(self.dimensions)

    @property
    def is_pass(self) -> bool:
        return self.verdict == "pass"
