"""Full split-agent loop: schedule -> record -> score -> stage advance (store)."""
import pytest


@pytest.fixture(autouse=True)
def _mock(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("SKIP_INTERVIEW_SIM", "true")
    from graph.provider import reset_provider
    reset_provider()


@pytest.mark.asyncio
async def test_full_loop_tech_then_hr():
    from tools.datastore import get_store
    from tools.interview_source import generate_mock_interview
    from graph.interview_graph import interview_app

    store = get_store()
    store.set_stage("resume_05", "tech_interview")

    # Tech round
    rec = await generate_mock_interview("resume_05", "tech")
    await interview_app.ainvoke(
        {"candidate_id": "resume_05", "interview_record": rec.to_dict(), "scores": {}},
        {"configurable": {"thread_id": "e2e_t"}})
    # mock score_candidate returns 82 -> pass -> hr_interview
    assert store.get_stage("resume_05") == "hr_interview"

    # HR round
    rec2 = await generate_mock_interview("resume_05", "hr")
    await interview_app.ainvoke(
        {"candidate_id": "resume_05", "interview_record": rec2.to_dict(), "scores": {}},
        {"configurable": {"thread_id": "e2e_h"}})
    assert store.get_stage("resume_05") == "offer_pending"
    assert store.get_report("resume_05", "hr_interview")
