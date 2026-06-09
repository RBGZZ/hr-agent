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
