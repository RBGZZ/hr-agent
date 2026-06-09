"""Tests for the LLM Judge engine."""
from judge.verdict import JudgeVerdict, DimensionResult


def test_judge_verdict_pass():
    v = JudgeVerdict(
        verdict="pass",
        score=85,
        dimensions={
            "结构正确性": DimensionResult(pass_=True, reason="要素齐全"),
            "语义合理性": DimensionResult(pass_=True, reason="内容合理"),
            "模板符合度": DimensionResult(pass_=True, reason="语气专业"),
            "专业度": DimensionResult(pass_=True, reason="表达得体"),
        },
    )
    assert v.verdict == "pass"
    assert v.dimensions_pass_rate == 1.0
    assert v.is_pass is True


def test_judge_verdict_fail():
    v = JudgeVerdict(
        verdict="fail",
        score=45,
        dimensions={
            "结构正确性": DimensionResult(pass_=False, reason="缺少评分"),
            "语义合理性": DimensionResult(pass_=True, reason="内容合理"),
            "模板符合度": DimensionResult(pass_=False, reason="语气不对"),
            "专业度": DimensionResult(pass_=True, reason=""),
        },
    )
    assert v.verdict == "fail"
    assert v.dimensions_pass_rate == 0.5
    assert v.is_pass is False
