"""DeepSeek live API test suite — 5 test classes, parameterized from YAML.

Run: pytest -m "slow" tests/test_deepseek_live.py
Save snapshots: pytest -m "slow" tests/test_deepseek_live.py --save-snapshots
Update snapshots: pytest -m "slow" tests/test_deepseek_live.py --update-snapshots
"""
import os
import pytest

pytestmark = [
    pytest.mark.slow,
    pytest.mark.requires_api_key,
    pytest.mark.skipif(
        not os.getenv("DEEPSEEK_API_KEY"),
        reason="DEEPSEEK_API_KEY not set in .env",
    ),
]

from graph.state import SceneType, IntentType

import yaml
from pathlib import Path

TEST_DATA_DIR = Path(__file__).parent / "test_data"


def _load_cases(filename: str) -> list[dict]:
    path = TEST_DATA_DIR / filename
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f).get("cases", [])


def _load_resumes():
    path = TEST_DATA_DIR / "fixtures" / "resumes.yaml"
    with open(path, "r", encoding="utf-8") as f:
        return {r["id"]: r for r in yaml.safe_load(f)["resumes"]}


def _load_jds():
    path = TEST_DATA_DIR / "fixtures" / "jds.yaml"
    with open(path, "r", encoding="utf-8") as f:
        return {j["id"]: j for j in yaml.safe_load(f)["jds"]}


_RESUMES = _load_resumes()
_JDS = _load_jds()


# 1. Scene Routing (14 cases)

class TestSceneRoutingLive:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("case", _load_cases("route_scene_cases.yaml"),
                             ids=lambda c: c["id"])
    async def test_route_scene(self, case, deepseek_provider,
                               save_snapshots, update_snapshots):
        result = await deepseek_provider.route_scene(
            case["input"]["stage"],
            case["input"]["conversation"],
        )
        assert "scene_type" in result
        assert result["scene_type"] in SceneType._value2member_map_
        assert 0 <= result["confidence"] <= 1
        assert result["intent"] in IntentType._value2member_map_
        assert len(result.get("reason", "")) > 0

        v = case.get("validate", {})
        if exp := v.get("expected_scene"):
            assert result["scene_type"] == exp
        if mn := v.get("min_confidence"):
            assert result["confidence"] >= mn
        if mx := v.get("max_confidence"):
            assert result["confidence"] <= mx
        if exp_i := v.get("expected_intent"):
            assert result["intent"] == exp_i

        # Snapshot
        from conftest import save_snapshot, load_snapshot, compare_snapshots
        tid = case["id"]
        if save_snapshots:
            save_snapshot("route_scene", tid, result, model="deepseek-chat")
        elif update_snapshots:
            save_snapshot("route_scene", tid, result, model="deepseek-chat")
        else:
            snap = load_snapshot("route_scene", tid)
            if snap:
                diffs = compare_snapshots(snap["output"], result)
                if diffs:
                    pytest.xfail(f"Snapshot changed for {tid}: {diffs}")


# 2. Candidate Scoring (auto-generated from cross-matrix)

SCORE_CASES = _load_cases("score_candidate_cases.yaml")
if not SCORE_CASES:
    PAIRS = [
        ("resume_01", "jd_01", 70, 100), ("resume_01", "jd_03", 60, 100),
        ("resume_02", "jd_02", 60, 100), ("resume_02", "jd_01", 15, 60),
        ("resume_03", "jd_01", 5, 50),   ("resume_03", "jd_04", 30, 75),
        ("resume_04", "jd_05", 70, 100), ("resume_04", "jd_01", 10, 55),
        ("resume_05", "jd_02", 30, 75),  ("resume_05", "jd_03", 5, 50),
        ("resume_06", "jd_03", 70, 100), ("resume_06", "jd_01", 50, 90),
        ("resume_07", "jd_07", 75, 100), ("resume_07", "jd_01", 10, 50),
        ("resume_08", "jd_14", 45, 90),  ("resume_08", "jd_01", 5, 50),
        ("resume_09", "jd_01", 30, 70),  ("resume_09", "jd_09", 35, 75),
        ("resume_10", "jd_16", 75, 100), ("resume_10", "jd_01", 10, 50),
        ("resume_11", "jd_01", 40, 80),  ("resume_11", "jd_02", 10, 55),
        ("resume_12", "jd_01", 35, 75),  ("resume_12", "jd_14", 40, 85),
        ("resume_13", "jd_01", 50, 90),  ("resume_13", "jd_15", 50, 95),
        ("resume_14", "jd_01", 45, 85),  ("resume_14", "jd_06", 50, 90),
        ("resume_15", "jd_01", 45, 85),  ("resume_15", "jd_03", 35, 80),
        ("resume_16", "jd_01", 50, 90),  ("resume_16", "jd_03", 45, 85),
    ]
    SCORE_CASES = [
        {"id": f"score_{i:02d}", "method": "score_candidate",
         "input": {"resume_id": rid, "jd_id": jid, "stage": "screening", "conversation": []},
         "validate": {"min_score": lo, "max_score": hi}}
        for i, (rid, jid, lo, hi) in enumerate(PAIRS)
    ]


class TestScoringLive:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("case", SCORE_CASES, ids=lambda c: c["id"])
    async def test_score_candidate(self, case, deepseek_provider,
                                   save_snapshots, update_snapshots):
        inp = case["input"]
        resume = _RESUMES[inp["resume_id"]]
        jd = _JDS[inp["jd_id"]]

        result = await deepseek_provider.score_candidate(
            resume=resume, jd=jd,
            stage=inp["stage"],
            conversation=inp.get("conversation", []),
        )

        assert "score" in result
        assert 0 <= result["score"] <= 100
        assert isinstance(result.get("reasons", []), list)
        assert isinstance(result.get("highlights", []), list)
        assert isinstance(result.get("concerns", []), list)

        v = case.get("validate", {})
        if mn := v.get("min_score"):
            assert result["score"] >= mn, f"score {result['score']} < {mn}"
        if mx := v.get("max_score"):
            assert result["score"] <= mx, f"score {result['score']} > {mx}"

        from conftest import save_snapshot, load_snapshot, compare_snapshots
        tid = case["id"]
        if save_snapshots:
            save_snapshot("score_candidate", tid, result, model="deepseek-chat")
        elif update_snapshots:
            save_snapshot("score_candidate", tid, result, model="deepseek-chat")
        else:
            snap = load_snapshot("score_candidate", tid)
            if snap:
                diffs = compare_snapshots(snap["output"], result)
                if diffs:
                    pytest.xfail(f"Snapshot changed for {tid}: {diffs}")


# 3. JD Matching

MATCH_CASES = _load_cases("match_jd_cases.yaml")
if not MATCH_CASES:
    MATCH_PAIRS = [
        ("resume_01", "jd_01", 80, 100), ("resume_02", "jd_02", 70, 100),
        ("resume_04", "jd_05", 80, 100), ("resume_06", "jd_03", 75, 100),
        ("resume_07", "jd_07", 75, 100), ("resume_10", "jd_16", 75, 100),
        ("resume_05", "jd_02", 35, 80),  ("resume_11", "jd_01", 35, 75),
        ("resume_13", "jd_01", 45, 85),  ("resume_03", "jd_01", 5, 50),
        ("resume_04", "jd_01", 10, 55),  ("resume_08", "jd_03", 5, 50),
    ]
    MATCH_CASES = [
        {"id": f"match_{i:02d}", "method": "match_jd",
         "input": {"resume_id": rid, "jd_id": jid},
         "validate": {"min_match_score": lo, "max_match_score": hi}}
        for i, (rid, jid, lo, hi) in enumerate(MATCH_PAIRS)
    ]


class TestMatchJDLive:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("case", MATCH_CASES, ids=lambda c: c["id"])
    async def test_match_jd(self, case, deepseek_provider,
                            save_snapshots, update_snapshots):
        resume = _RESUMES[case["input"]["resume_id"]]
        jd = _JDS[case["input"]["jd_id"]]

        result = await deepseek_provider.match_jd(resume=resume, jd=jd)

        assert "match_score" in result
        assert 0 <= result["match_score"] <= 100
        assert "dimension_scores" in result
        for dim in ["skill", "experience", "education"]:
            assert dim in result["dimension_scores"], f"Missing {dim}"

        v = case.get("validate", {})
        if mn := v.get("min_match_score"):
            assert result["match_score"] >= mn
        if mx := v.get("max_match_score"):
            assert result["match_score"] <= mx

        from conftest import save_snapshot, load_snapshot, compare_snapshots
        tid = case["id"]
        if save_snapshots:
            save_snapshot("match_jd", tid, result, model="deepseek-chat")


# 4. Response Generation (with Judge)

RESPONSE_CASES = _load_cases("generate_response_cases.yaml")
if not RESPONSE_CASES:
    RESPONSE_CASES = [
        {"id": "gr_greeting_01", "method": "generate_response",
         "input": {"scene": "greeting", "candidate_name": "张三", "stage": "new_greeting",
                   "tool_results": {}, "scores": {}, "template": "{}"},
         "rubric": {"must_include": ["候选人称呼", "公司/岗位简介"]}},
        {"id": "gr_resume_screen_01", "method": "generate_response",
         "input": {"scene": "resume_screen", "candidate_name": "张三", "stage": "screening",
                   "tool_results": {"get_candidate_resume": {"parsed": {"skills": ["Java", "Spring"]}},
                                    "match_jd": {"overall_score": 78, "dimensions": {"skill": 85, "experience": 72, "education": 80}}},
                   "scores": {"screening": {"score": 82}}, "template": "{}"},
         "rubric": {"must_include": ["匹配度评分", "候选人亮点", "风险提示", "建议操作"]}},
        {"id": "gr_interview_invite_01", "method": "generate_response",
         "input": {"scene": "interview_invite", "candidate_name": "李四", "stage": "screening",
                   "tool_results": {"schedule_interview": {"interview_id": "int_001", "status": "scheduled"}},
                   "scores": {}, "template": "{}"},
         "rubric": {"must_include": ["面试时间选项", "面试形式", "预计时长"]}},
        {"id": "gr_general_chat_01", "method": "generate_response",
         "input": {"scene": "general_chat", "candidate_name": "王五", "stage": "communicating",
                   "tool_results": {}, "scores": {}, "template": "{}"},
         "rubric": {"tone": "自然友好"}},
        {"id": "gr_salary_talk_01", "method": "generate_response",
         "input": {"scene": "salary_talk", "candidate_name": "张三", "stage": "communicating",
                   "tool_results": {}, "scores": {}, "template": "{}"},
         "rubric": {"must_include": ["薪资范围", "福利亮点"]}},
        {"id": "gr_follow_up_01", "method": "generate_response",
         "input": {"scene": "follow_up", "candidate_name": "李四", "stage": "pending_interview",
                   "tool_results": {}, "scores": {}, "template": "{}"},
         "rubric": {"must_include": ["跟进事项", "截止时间(如有)"]}},
        {"id": "gr_interview_feedback_01", "method": "generate_response",
         "input": {"scene": "interview_feedback", "candidate_name": "王五", "stage": "interviewed",
                   "tool_results": {"get_interview_feedback": {"ratings": {"communication": 4, "technical": 4, "overall": 4}}},
                   "scores": {"interviewed": {"score": 80, "reasons": ["技术扎实"], "highlights": ["表达清晰"], "concerns": ["经验略浅"]}}, "template": "{}"},
         "rubric": {"must_include": ["各维度评分", "综合评价", "建议"]}},
        {"id": "gr_objection_handle_01", "method": "generate_response",
         "input": {"scene": "objection_handle", "candidate_name": "赵六", "stage": "communicating",
                   "tool_results": {}, "scores": {}, "template": "{}"},
         "rubric": {"must_include": ["对异议的回应", "解决方案"]}},
    ]


class TestResponseLive:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("case", RESPONSE_CASES, ids=lambda c: c["id"])
    async def test_generate_response(self, case, deepseek_provider, judge_provider,
                                     save_snapshots, update_snapshots):
        inp = case["input"]
        rubric = case.get("rubric", {})

        response_text = await deepseek_provider.generate_response(
            scene=inp["scene"], candidate_name=inp["candidate_name"],
            stage=inp["stage"],
            tool_results=inp.get("tool_results", {}),
            scores=inp.get("scores", {}),
            template=inp.get("template", "{}"),
        )

        assert isinstance(response_text, str)
        assert len(response_text) > 0

        from judge.rubric import get_response_rubric
        full_rubric = get_response_rubric(inp["scene"])
        full_rubric.update(rubric)

        verdict = await judge_provider.evaluate_response(
            response=response_text, scene=inp["scene"],
            stage=inp["stage"], candidate_name=inp["candidate_name"],
            rubric=full_rubric,
        )

        assert verdict.score >= 50, f"Judge score {verdict.score} < 50. Issues: {verdict.issues}"
        assert verdict.dimensions_pass_rate >= 0.75, \
            f"Dimensions pass rate {verdict.dimensions_pass_rate:.0%} < 75%"

        from conftest import save_snapshot
        tid = case["id"]
        if save_snapshots:
            save_snapshot("response", tid,
                          {"response": response_text, "judge_score": verdict.score},
                          model="deepseek-chat",
                          judge_verdict={"verdict": verdict.verdict, "score": verdict.score})


# 5. Conversation Summary

SUMMARY_CASES = _load_cases("summarize_cases.yaml")
if not SUMMARY_CASES:
    SUMMARY_CASES = [
        {"id": "sm_normal_01", "method": "summarize_conversation",
         "input": {"messages": [
             {"role": "candidate", "content": "您好，我对这个岗位感兴趣"},
             {"role": "hr", "content": "你好，请发一份简历"},
             {"role": "candidate", "content": "好的，这是我的简历"},
         ]}},
        {"id": "sm_empty_01", "method": "summarize_conversation",
         "input": {"messages": []}},
        {"id": "sm_single_01", "method": "summarize_conversation",
         "input": {"messages": [{"role": "candidate", "content": "你好"}]}},
    ]


class TestSummaryLive:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("case", SUMMARY_CASES, ids=lambda c: c["id"])
    async def test_summarize_conversation(self, case, deepseek_provider):
        result = await deepseek_provider.summarize_conversation(
            case["input"]["messages"]
        )
        assert "summary" in result
        assert "key_points" in result
        assert isinstance(result["summary"], str)
        assert isinstance(result["key_points"], list)
