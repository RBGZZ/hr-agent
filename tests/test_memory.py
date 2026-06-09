from runtime.memory import assemble_context


def _fake_summarize(rows):
    return f"[摘要{len(rows)}行]"


def test_under_threshold_keeps_all_verbatim():
    rows = [{"role": "candidate", "content": "x"}] * 5
    ctx = assemble_context(facts="F", resume_summary="R", rows=rows,
                           compaction={"summary": "", "offset": 0},
                           threshold_tokens=10_000, summarize=_fake_summarize,
                           count_tokens=lambda s: len(s))
    assert ctx["recent"] == rows and ctx["summary"] == ""


def test_over_threshold_compresses_oldest_first():
    rows = [{"role": "candidate", "content": "abcdefghij"}] * 50
    ctx = assemble_context(facts="F", resume_summary="R", rows=rows,
                           compaction={"summary": "", "offset": 0},
                           threshold_tokens=120, summarize=_fake_summarize,
                           count_tokens=lambda s: len(s))
    assert ctx["summary"].startswith("[摘要")        # oldest folded into summary
    assert len(ctx["recent"]) < 50                    # suffix bounded
    assert ctx["new_offset"] > 0                      # offset advanced


def test_resume_summary_generated_once_then_cached():
    from runtime.memory import resume_summary
    from runtime.session_store import SessionState
    calls = {"raw": 0, "sum": 0}

    def raw_loader(ref):
        calls["raw"] += 1
        return f"RAW:{ref}"

    def summarize(text):
        calls["sum"] += 1
        return f"SUM:{text}"

    s = SessionState(candidate_id="c1", resume={"ref": "resume_01.pdf"})
    a = resume_summary(s, raw_loader, summarize)
    b = resume_summary(s, raw_loader, summarize)
    assert a == b == "SUM:RAW:resume_01.pdf"
    assert calls["raw"] == 1 and calls["sum"] == 1   # generated only on first read
    assert s.resume["summary"] == a
