"""InterviewScoreNode — interview scoring (tech or HR)."""
from graph.state import AgentState
from graph.provider import get_llm_provider
from config.logging_setup import get_logger

logger = get_logger("graph.interview_score")


async def interview_score_node(state: AgentState) -> AgentState:
    provider = get_llm_provider()
    transcript = state.get("interview_transcript", [])
    feedback = state.get("tool_results", {}).get("get_interview_feedback", {})

    # Build conversation from transcript or feedback
    if transcript:
        conversation = [{"role": m["role"], "content": m["content"]} for m in transcript]
    elif feedback:
        conversation = [{"role": "system", "content": f"面试反馈: {feedback}"}]
    else:
        conversation = state.get("conversation", [])

    result = await provider.score_candidate(
        resume={}, jd={},
        stage=state.get("current_stage", "tech_interview"),
        conversation=conversation,
    )

    scores = dict(state.get("scores", {}))
    key = state.get("current_stage", "interview")
    scores[key] = result

    # Advance stage on pass
    updates: AgentState = {"scores": scores}
    score_val = result.get("score", 0)
    if score_val >= 60:
        if key == "tech_interview":
            updates["current_stage"] = "hr_interview"
        elif key == "hr_interview":
            updates["current_stage"] = "offer_pending"

    logger.info(f"interview_scored stage={key} score={score_val}", extra={
        "event": "interview_scored", "stage": key, "score": score_val,
    })

    return updates
