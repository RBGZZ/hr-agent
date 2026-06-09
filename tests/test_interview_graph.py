"""Interview scoring graph: ingest, score, report."""
import pytest
from graph.nodes.interview.ingest_record import ingest_record_node


@pytest.mark.asyncio
async def test_ingest_rejects_empty_record():
    state = {"interview_record": {"candidate_id": "c", "interview_id": "i",
                                  "interview_type": "tech", "transcript": [], "feedback": {}}}
    result = await ingest_record_node(state)
    assert result.get("error")


@pytest.mark.asyncio
async def test_ingest_accepts_record_with_transcript():
    state = {"interview_record": {"candidate_id": "c", "interview_id": "i",
                                  "interview_type": "tech",
                                  "transcript": [{"role": "user", "content": "ans"}], "feedback": {}}}
    result = await ingest_record_node(state)
    assert not result.get("error")
    assert result["current_stage"] == "tech_interview"


@pytest.mark.asyncio
async def test_score_node_produces_verdict(monkeypatch):
    from graph.nodes.interview import score as mod

    class _P:
        async def score_candidate(self, **kw):
            return {"score": 75, "reasons": ["r"], "highlights": ["h"], "concerns": []}
    monkeypatch.setattr(mod, "get_llm_provider", lambda: _P())

    state = {"current_stage": "tech_interview",
             "interview_record": {"candidate_id": "c", "interview_id": "i", "interview_type": "tech",
                                  "transcript": [{"role": "user", "content": "ans"}], "feedback": {}},
             "scores": {}}
    result = await mod.interview_score_node(state)
    assert result["verdict"] == "pass"          # 75 >= 60
    assert result["scores"]["tech_interview"]["score"] == 75


@pytest.mark.asyncio
async def test_score_node_fail_below_threshold(monkeypatch):
    from graph.nodes.interview import score as mod
    class _P:
        async def score_candidate(self, **kw):
            return {"score": 40, "reasons": [], "highlights": [], "concerns": ["weak"]}
    monkeypatch.setattr(mod, "get_llm_provider", lambda: _P())
    state = {"current_stage": "hr_interview",
             "interview_record": {"candidate_id": "c", "interview_id": "i", "interview_type": "hr",
                                  "transcript": [], "feedback": {"overall": "meh"}}, "scores": {}}
    result = await mod.interview_score_node(state)
    assert result["verdict"] == "fail"
