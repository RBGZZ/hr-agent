"""ResumeScoreNode — DeepSeek resume scoring."""
from graph.state import AgentState
from graph.provider import get_llm_provider
from tools.datastore import get_store
from config.logging_setup import get_logger

logger = get_logger("graph.resume_score")


async def resume_score_node(state: AgentState) -> AgentState:
    provider = get_llm_provider()
    tr = state.get("tool_results", {})
    resume_data = tr.get("get_candidate_resume", {}).get("parsed", {})
    jd_data = {"title": "默认岗位", "requirements": ["相关经验", "技术能力"]}

    result = await provider.score_candidate(
        resume=resume_data, jd=jd_data,
        stage="resume_screening",
        conversation=state.get("conversation", []),
    )

    scores = dict(state.get("scores", {}))
    scores["resume"] = result

    updates: AgentState = {"scores": scores}
    if result.get("score", 0) >= 60:
        updates["current_stage"] = "tech_interview"
        get_store().set_stage(state.get("candidate_id", ""), "tech_interview")

    logger.info(f"resume_scored score={result.get('score')}", extra={
        "event": "resume_scored", "score": result.get("score"),
    })

    return updates
