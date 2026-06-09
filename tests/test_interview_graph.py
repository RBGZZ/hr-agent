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


@pytest.mark.asyncio
async def test_report_writes_back_and_advances(monkeypatch):
    from graph.nodes.interview import report as mod
    from tools.datastore import get_store
    get_store().set_stage("resume_02", "tech_interview")
    state = {"candidate_id": "resume_02", "current_stage": "tech_interview", "verdict": "pass",
             "scores": {"tech_interview": {"score": 78, "verdict": "pass",
                                           "highlights": ["稳"], "concerns": []}}}
    result = await mod.report_node(state)
    assert result["report"]
    assert get_store().get_stage("resume_02") == "hr_interview"          # next_stage applied
    assert get_store().get_scores("resume_02")["tech_interview"]["score"] == 78
    assert get_store().get_report("resume_02", "tech_interview")


@pytest.mark.asyncio
async def test_interview_graph_end_to_end(monkeypatch):
    import graph.nodes.interview.score as smod
    class _P:
        async def score_candidate(self, **kw):
            return {"score": 82, "reasons": [], "highlights": ["强"], "concerns": []}
    monkeypatch.setattr(smod, "get_llm_provider", lambda: _P())

    from graph.interview_graph import interview_app, INTERVIEW_NODES
    from tools.datastore import get_store
    get_store().set_stage("resume_03", "tech_interview")
    init = {"candidate_id": "resume_03",
            "interview_record": {"candidate_id": "resume_03", "interview_id": "int_t",
                                 "interview_type": "tech",
                                 "transcript": [{"role": "user", "content": "我用过 Spring"}],
                                 "feedback": {}}, "scores": {}}
    result = await interview_app.ainvoke(init, {"configurable": {"thread_id": "iv_resume_03"}})
    assert result["verdict"] == "pass"
    assert result["report"]
    assert get_store().get_stage("resume_03") == "hr_interview"
    assert INTERVIEW_NODES == ["ingest_record", "interview_score", "report"]


@pytest.mark.asyncio
async def test_mock_interview_source_produces_record(monkeypatch):
    monkeypatch.setenv("SKIP_INTERVIEW_SIM", "true")   # force canned path (no live API)
    from tools.interview_source import generate_mock_interview
    from tools.datastore import get_store
    rec = await generate_mock_interview("resume_01", "tech")
    assert rec.has_content()                      # canned transcript present
    assert rec.interview_type == "tech"
    stored = get_store().get_interview_record("resume_01", rec.interview_id)
    assert stored is not None
