"""Assemble the bounded working context fed to the LLM, compressing oldest-first
when the estimate nears the configurable threshold. The on-disk log is never changed."""


def assemble_context(facts, resume_summary, rows, compaction, threshold_tokens,
                     summarize, count_tokens):
    summary = compaction.get("summary", "")
    offset = compaction.get("offset", 0)
    recent = rows[offset:]

    def size(rec):
        joined = "\n".join(r.get("content", "") for r in rec)
        return (count_tokens(facts) + count_tokens(resume_summary)
                + count_tokens(summary) + count_tokens(joined))

    # Fold oldest recent rows into the summary until under threshold (keep >=1 recent).
    while len(recent) > 1 and size(recent) > threshold_tokens:
        fold_n = max(1, len(recent) // 4)
        folded, recent = recent[:fold_n], recent[fold_n:]
        summary = (summary + " " + summarize(folded)).strip()
        offset += fold_n

    return {"facts": facts, "resume_summary": resume_summary,
            "summary": summary, "recent": recent, "new_offset": offset}


def resume_summary(state, raw_loader, summarize):
    """Return the cached resume summary, generating it once on first read.

    The raw resume stays referenced by `state.resume['ref']` (source index); only the
    summary is kept in the session — raw text is loaded at most once."""
    cached = state.resume.get("summary")
    if cached:
        return cached
    ref = state.resume.get("ref")
    summary = summarize(raw_loader(ref)) if ref else ""
    state.resume["summary"] = summary
    return summary
