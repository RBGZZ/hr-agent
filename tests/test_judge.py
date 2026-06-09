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


# ── IJudge abstract base ──

from judge.base import IJudge


def test_ijudge_cannot_instantiate():
    with pytest.raises(TypeError):
        IJudge()


def test_ijudge_defines_required_methods():
    import inspect
    for m in ['evaluate_response', 'evaluate_scene_route', 'evaluate_score']:
        assert hasattr(IJudge, m), f"IJudge missing method: {m}"
        assert getattr(IJudge, m).__isabstractmethod__, f"{m} must be abstract"


# ── Rubric ──

import pytest
from judge.rubric import get_response_rubric, RUBRIC_RESPONSE, RUBRIC_SCORE


def test_rubric_response_has_all_dimensions():
    r = get_response_rubric("resume_screen")
    assert "结构正确性" in r["dimensions"]
    assert "语义合理性" in r["dimensions"]
    assert "模板符合度" in r["dimensions"]
    assert "专业度" in r["dimensions"]


def test_rubric_response_scene_specific():
    r = get_response_rubric("resume_screen")
    assert len(r["must_include"]) >= 4


def test_rubric_score_has_expected_range():
    assert RUBRIC_SCORE["dimensions"]["score_range"]["weight"] == 0.30


# ── DeepSeekJudge ──

import os


@pytest.mark.skipif(
    not os.getenv("DEEPSEEK_API_KEY"),
    reason="DEEPSEEK_API_KEY not set",
)
@pytest.mark.slow
@pytest.mark.asyncio
async def test_deepseek_judge_evaluates_response():
    from judge.deepseek_judge import DeepSeekJudge
    judge = DeepSeekJudge()
    result = await judge.evaluate_response(
        response="张三的简历匹配度为82分。亮点：阿里5年Java经验。风险点：跳槽略频繁。建议：约面试进一步考察。",
        scene="resume_screen",
        stage="resume_screening",
        candidate_name="张三",
        rubric={
            "must_include": ["匹配度评分", "候选人亮点", "风险提示", "建议操作"],
            "tone": "专业客观",
            "dimensions": {
                "结构正确性": {"weight": 0.35, "description": "", "criteria": ""},
                "语义合理性": {"weight": 0.30, "description": "", "criteria": ""},
                "模板符合度": {"weight": 0.20, "description": "", "criteria": ""},
                "专业度": {"weight": 0.15, "description": "", "criteria": ""},
            },
            "forbidden_patterns": [],
        },
    )
    assert isinstance(result, JudgeVerdict)
    assert result.verdict in ("pass", "fail", "borderline")
    assert 0 <= result.score <= 100
    assert len(result.dimensions) == 4


@pytest.mark.skipif(
    not os.getenv("QWEN_API_KEY"),
    reason="QWEN_API_KEY not set",
)
@pytest.mark.slow
@pytest.mark.asyncio
async def test_qwen_judge_evaluates_response():
    from judge.qwen_judge import QwenJudge
    judge = QwenJudge()
    result = await judge.evaluate_response(
        response="张三的简历匹配度为82分。亮点：阿里5年Java经验。风险点：跳槽略频繁。建议：约面试进一步考察。",
        scene="resume_screen",
        stage="resume_screening",
        candidate_name="张三",
        rubric={
            "must_include": ["匹配度评分", "候选人亮点", "风险提示", "建议操作"],
            "tone": "专业客观",
            "dimensions": {
                "结构正确性": {"weight": 0.35, "description": "", "criteria": ""},
                "语义合理性": {"weight": 0.30, "description": "", "criteria": ""},
                "模板符合度": {"weight": 0.20, "description": "", "criteria": ""},
                "专业度": {"weight": 0.15, "description": "", "criteria": ""},
            },
            "forbidden_patterns": [],
        },
    )
    assert isinstance(result, JudgeVerdict)
    assert result.verdict in ("pass", "fail", "borderline")
    assert 0 <= result.score <= 100
    assert len(result.dimensions) == 4
