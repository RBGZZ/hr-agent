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
