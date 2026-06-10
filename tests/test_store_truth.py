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

