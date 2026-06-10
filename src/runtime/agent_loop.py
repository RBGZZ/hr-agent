"""LLM tool-use agent loop. The active skill's body is the system prompt; tools are
restricted to the skill's allowed-tools (allowlist enforced here). The loop runs until
the model emits a `finish` action, then returns a structured result.
"""
import json


async def run_skill(skill, ctx, provider, registry, max_iters: int = 10, allowed_tools=None) -> dict:
    messages = [{"role": "system", "content": skill.body}]
    if ctx:
        messages.append({"role": "user", "content": str(ctx)})
    allowed = set(allowed_tools if allowed_tools is not None else skill.allowed_tools)
    tool_calls: list[dict] = []

    for _ in range(max_iters):
        action = await provider.tool_use(messages, list(allowed))
        atype = action.get("type")

        if atype == "tool_call":
            name = action.get("name")
            if name not in allowed:                       # allowlist enforced
                messages.append({"role": "tool", "name": name,
                                 "content": f"ERROR: tool {name} not allowed in this skill"})
                continue
            tool_calls.append({
                "name": name,
                "arguments": action.get("arguments", {}),
            })

            # OpenAI API requires: assistant(tool_calls) → tool(result) paired.
            tc_id = action.get("tool_call_id", "")
            messages.append({
                "role": "assistant",
                "content": None,
                "tool_calls": [{
                    "id": tc_id,
                    "type": "function",
                    "function": {
                        "name": name,
                        "arguments": json.dumps(action.get("arguments", {}), ensure_ascii=False),
                    },
                }],
            })

            res = await registry.execute(name, **action.get("arguments", {}))
            data = res.data if hasattr(res, "data") else res
            # Record result details for trace display
            tool_calls[-1]["result_summary"] = res.summary
            tool_calls[-1]["result_status"] = res.status
            messages.append({"role": "tool", "tool_call_id": tc_id, "content": str(data)})
            continue

        if atype == "finish":
            return {"reply": action.get("reply", ""),
                    "outcome": action.get("outcome", "stay"),
                    "audience": action.get("audience", "candidate"),
                    "state_updates": action.get("state_updates", {}),
                    "tool_calls": tool_calls}

    return {"reply": "", "outcome": "stay", "audience": "candidate", "state_updates": {},
            "tool_calls": tool_calls}
