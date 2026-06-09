"""Score an interview record — MVP reuses provider.score_candidate."""
from graph.state import AgentState
from graph.provider import get_llm_provider
from config.logging_setup import get_logger

logger = get_logger("graph.interview.score")
PASS_THRESHOLD = 60


async def interview_score_node(state: AgentState) -> AgentState:
    provider = get_llm_provider()
    rec = state.get("interview_record", {}) or {}
    stage = state.get("current_stage", "tech_interview")

    if rec.get("transcript"):
        conversation = [{"role": m["role"], "content": m["content"]} for m in rec["transcript"]]
    else:
        conversation = [{"role": "system", "content": f"面试反馈: {rec.get('feedback', {})}"}]

    result = await provider.score_candidate(resume={}, jd={}, stage=stage, conversation=conversation)
    score_val = result.get("score", 0)
    verdict = "pass" if score_val >= PASS_THRESHOLD else "fail"

    scores = dict(state.get("scores", {}))
    scores[stage] = {**result, "verdict": verdict}

    logger.info(f"interview_scored stage={stage} score={score_val} verdict={verdict}",
                extra={"event": "interview_scored", "stage": stage, "score": score_val})
    return {"scores": scores, "verdict": verdict}
