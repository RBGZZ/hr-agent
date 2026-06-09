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


def to_openai_tools(names) -> list[dict]:
    """Build the OpenAI `tools=[...]` list for the given tool names + the finish tool."""
    out = []
    for n in names:
        props = TOOL_SCHEMA_MAP.get(n, {})
        out.append({
            "type": "function",
            "function": {
                "name": n,
                "description": f"工具 {n}",
                "parameters": {
                    "type": "object",
                    "properties": {k: {"type": v} for k, v in props.items()},
                    "required": list(props.keys()),
                },
            },
        })
    out.append(FINISH_TOOL)
    return out
