"""Ingest + validate an InterviewRecord into state."""
from graph.state import AgentState
from config.logging_setup import get_logger

logger = get_logger("graph.interview.ingest")


async def ingest_record_node(state: AgentState) -> AgentState:
    rec = state.get("interview_record", {}) or {}
    has_content = bool(rec.get("transcript") or rec.get("feedback"))
    if not has_content:
        logger.warning("ingest: empty record (no transcript/feedback)")
        return {"error": "interview_record_empty"}
    itype = rec.get("interview_type", "tech")
    stage = "hr_interview" if itype == "hr" else "tech_interview"
    logger.info(f"ingest record type={itype}", extra={"event": "interview_ingest",
                "candidate_id": rec.get("candidate_id", "")})
    return {"current_stage": stage, "error": None}
