"""ResumeScreenWorkflow — check resume first, then get_resume + match_jd → ScoreNode."""
from graph.state import AgentState
from tools import get_tool_registry
from tools.base import ToolCall
from config.logging_setup import get_logger

logger = get_logger("graph.resume_screen_workflow")


async def resume_screen_workflow_node(state: AgentState) -> AgentState:
    registry = get_tool_registry()
    cid = state.get("candidate_id", "")
    jd_id = state.get("active_jd_id", "jd_01")
    has_resume = state.get("has_resume", False)

    # No resume → ask candidate to send one, skip scoring
    if not has_resume:
        logger.info(f"resume_missing candidate={cid}, asking for resume", extra={
            "event": "resume_missing", "candidate_id": cid,
        })
        result = await registry.execute("send_message", candidate_id=cid,
            content="你好，方便把你的简历发过来吗？收到后我可以帮你分析跟岗位的匹配度。")
        return {
            "tool_results": {"send_message": result.data},
            "tool_call_log": [{"tool": "send_message", "action": "ask_resume", "result": result.data}],
            "pending_response": "候选人暂无简历，已自动发送请求。请等待候选人发送简历后再进行筛选。",
        }

    # Has resume → proceed with screening
    results = await registry.batch_execute([
        ToolCall("get_candidate_resume", {"candidate_id": cid}),
        ToolCall("match_jd", {"resume_id": cid, "jd_id": jd_id}),
    ])

    tool_log = [
        {"tool": "get_candidate_resume", "result": results[0].data},
        {"tool": "match_jd", "result": results[1].data},
    ]

    logger.info(f"resume_screened candidate={cid} jd={jd_id}", extra={
        "event": "resume_screened", "candidate_id": cid, "jd_id": jd_id,
    })

    return {
        "tool_results": {
            "get_candidate_resume": results[0].data,
            "match_jd": results[1].data,
        },
        "tool_call_log": tool_log,
    }
