"""OpenAI-style function schemas for the registered tools — shared by the DeepSeek
function-calling bridge (llm/deepseek.py) and the MCP server (mcp_server/server.py).

Kept here (not in mcp_server) so the LLM layer doesn't import the heavy `mcp` package.
"""

TOOL_SCHEMA_MAP = {
    "get_candidate_state": {"candidate_id": "string"},
    "get_candidate_resume": {"candidate_id": "string"},
    "search_candidates": {"filters": "object"},
    "update_candidate_stage": {"candidate_id": "string", "new_stage": "string"},
    "add_candidate_tag": {"candidate_id": "string", "tag": "string"},
    "send_message": {"candidate_id": "string", "content": "string"},
    "get_conversation_history": {"candidate_id": "string", "limit": "integer"},
    "send_greeting": {"candidate_id": "string"},
    "send_offer": {"candidate_id": "string", "content": "string"},
    "send_rejection": {"candidate_id": "string", "content": "string"},
    "parse_resume": {"resume_text": "string"},
    "match_jd": {"resume_id": "string", "jd_id": "string"},
    "save_score": {"candidate_id": "string", "stage": "string", "score_data": "object"},
    "schedule_interview": {"candidate_id": "string", "time_slot": "string", "type": "string"},
    "get_interview_feedback": {"interview_id": "string"},
    "cancel_interview": {"interview_id": "string", "reason": "string"},
    "get_pipeline_stats": {"hr_id": "string"},
    "get_stage_history": {"candidate_id": "string"},
    "get_upcoming_interviews": {"hr_id": "string"},
}

# The synthetic tool a skill calls to end its turn with a structured outcome.
FINISH_TOOL = {
    "type": "function",
    "function": {
        "name": "finish",
        "description": "结束本轮并给出结论。outcome 决定阶段是否推进。",
        "parameters": {
            "type": "object",
            "properties": {
                "outcome": {"type": "string", "enum": ["stay", "advance", "pass", "fail"]},
                "reply": {"type": "string", "description": "面向 audience 的回复文本"},
                "audience": {"type": "string", "enum": ["candidate", "hr"]},
            },
            "required": ["outcome"],
        },
    },
}


_DESCRIPTIONS = {
    "get_candidate_state": "获取候选人当前状态（姓名、阶段、标签）",
    "get_candidate_resume": "从系统获取候选人的完整简历（教育、工作经历、技能等）",
    "search_candidates": "按条件搜索候选人列表",
    "update_candidate_stage": "更新候选人的招聘阶段",
    "add_candidate_tag": "给候选人添加标签",
    "send_message": "向候选人发送一条聊天消息（系统会自动模拟对方回复）",
    "get_conversation_history": "获取与候选人的对话历史记录",
    "send_greeting": "向候选人发送预设的打招呼消息",
    "send_offer": "向候选人发送录用通知（仅HR决策授权后可用）",
    "send_rejection": "向候选人发送拒信（仅HR决策授权后可用）",
    "parse_resume": "解析简历文本提取结构化信息",
    "match_jd": "计算候选人与岗位JD的匹配度分数",
    "save_score": "保存候选人的评分结果",
    "schedule_interview": "为候选人安排面试时间",
    "get_interview_feedback": "获取候选人的面试反馈和评分",
    "cancel_interview": "取消已安排的面试",
    "get_pipeline_stats": "获取招聘流程的统计数据",
    "get_stage_history": "获取候选人的阶段变更历史",
    "get_upcoming_interviews": "获取HR近期的面试安排",
}


def to_openai_tools(names) -> list[dict]:
    """Build the OpenAI `tools=[...]` list for the given tool names + the finish tool."""
    out = []
    for n in names:
        props = TOOL_SCHEMA_MAP.get(n, {})
        desc = _DESCRIPTIONS.get(n, f"工具 {n}")
        out.append({
            "type": "function",
            "function": {
                "name": n,
                "description": desc,
                "parameters": {
                    "type": "object",
                    "properties": {k: {"type": v} for k, v in props.items()},
                    "required": list(props.keys()),
                },
            },
        })
    out.append(FINISH_TOOL)
    return out
