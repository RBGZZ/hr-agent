"""Build HR-facing report, apply pipeline rule, write back to store (pull-mode)."""
from graph.state import AgentState
from tools.datastore import get_store
from pipeline.rules import next_stage
from config.logging_setup import get_logger

logger = get_logger("graph.interview.report")


async def report_node(state: AgentState) -> AgentState:
    cid = state.get("candidate_id", "")
    stage = state.get("current_stage", "tech_interview")
    verdict = state.get("verdict", "fail")
    sd = state.get("scores", {}).get(stage, {})

    report = (
        f"【{stage} 评分报告】\n"
        f"得分: {sd.get('score', 'N/A')} | 结论: {verdict}\n"
        f"亮点: {'、'.join(sd.get('highlights', [])) or '—'}\n"
        f"风险: {'、'.join(sd.get('concerns', [])) or '—'}\n"
        f"建议: {'进入下一环节' if verdict == 'pass' else '建议淘汰（拒信需人工发送）'}"
    )

    store = get_store()
    store.save_score(cid, stage, sd)
    store.save_report(cid, stage, report)
    advanced = next_stage(stage, verdict)
    store.set_stage(cid, advanced)          # pull-mode: only write store, never message candidate

    logger.info(f"report stage={stage}->{advanced} verdict={verdict}",
                extra={"event": "interview_report", "candidate_id": cid, "next_stage": advanced})
    return {"report": report, "current_stage": advanced}
