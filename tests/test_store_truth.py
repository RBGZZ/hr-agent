"""CandidateStore as source of truth: stage, records, scores, reports."""
from tools.datastore import CandidateStore, InterviewRecord


def _store():
    return CandidateStore()


def test_get_set_stage_roundtrip():
    s = _store()
    assert s.get_stage("resume_01") == "new_greeting"   # default
    s.set_stage("resume_01", "tech_interview")
    assert s.get_stage("resume_01") == "tech_interview"


def test_interview_record_roundtrip():
    s = _store()
    rec = InterviewRecord(candidate_id="resume_01", interview_id="int_x",
                          interview_type="tech",
                          transcript=[{"role": "assistant", "content": "Q?"}])
    s.save_interview_record(rec)
    got = s.get_interview_record("resume_01", "int_x")
    assert got is not None
    assert got.interview_type == "tech"
    assert got.has_content() is True


def test_record_has_content_requires_transcript_or_feedback():
    empty = InterviewRecord(candidate_id="c", interview_id="i", interview_type="tech")
    assert empty.has_content() is False
    with_fb = InterviewRecord(candidate_id="c", interview_id="i", interview_type="hr",
                              feedback={"overall": "good"})
    assert with_fb.has_content() is True


def test_scores_and_report_roundtrip():
    s = _store()
    s.save_score("resume_01", "tech_interview", {"score": 80, "verdict": "pass"})
    s.save_report("resume_01", "tech_interview", "扎实")
    assert s.get_scores("resume_01")["tech_interview"]["score"] == 80
    assert s.get_report("resume_01", "tech_interview") == "扎实"


import pytest
from graph.state import AgentState


@pytest.mark.asyncio
async def test_resume_score_persists_stage_to_store(monkeypatch):
    from graph.nodes.scores import resume_score as mod
    from tools.datastore import get_store

    class _P:
        async def score_candidate(self, **kw):
            return {"score": 82, "reasons": [], "highlights": [], "concerns": []}
    monkeypatch.setattr(mod, "get_llm_provider", lambda: _P())

    get_store().set_stage("resume_01", "resume_screening")
    state: AgentState = {"candidate_id": "resume_01", "current_stage": "resume_screening",
                         "tool_results": {"get_candidate_resume": {"parsed": {"skills": ["Java"]}}},
                         "scores": {}}
    await mod.resume_score_node(state)
    assert get_store().get_stage("resume_01") == "tech_interview"


@pytest.mark.asyncio
async def test_entry_reads_stage_from_store():
    from graph.nodes.entry import entry_node
    from tools.datastore import get_store
    get_store().set_stage("resume_01", "tech_interview")
    # state carries a STALE stage; entry must prefer the store's value
    result = await entry_node({"candidate_id": "resume_01", "current_stage": "new_greeting"})
    assert result["current_stage"] == "tech_interview"
