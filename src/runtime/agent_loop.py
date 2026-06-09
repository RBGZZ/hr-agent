"""LLM tool-use agent loop. The active skill's body is the system prompt; tools are
restricted to the skill's allowed-tools (allowlist enforced here). The loop runs until
the model emits a `finish` action, then returns a structured result.
"""


async def run_skill(skill, ctx, provider, registry, max_iters: int = 10, allowed_tools=None) -> dict:
    messages = [{"role": "system", "content": skill.body}]
    if ctx:
        messages.append({"role": "user", "content": str(ctx)})
    allowed = set(allowed_tools if allowed_tools is not None else skill.allowed_tools)

    for _ in range(max_iters):
        action = await provider.tool_use(messages, list(allowed))
        atype = action.get("type")

        if atype == "tool_call":
            name = action.get("name")
            if name not in allowed:                       # allowlist enforced
                messages.append({"role": "tool", "name": name,
                                 "content": f"ERROR: tool {name} not allowed in this skill"})
                continue
            res = await registry.execute(name, **action.get("arguments", {}))
            data = res.data if hasattr(res, "data") else res
            messages.append({"role": "tool", "name": name, "content": str(data)})
            continue

        if atype == "finish":
            return {"reply": action.get("reply", ""),
                    "outcome": action.get("outcome", "stay"),
                    "audience": action.get("audience", "candidate"),
                    "state_updates": action.get("state_updates", {})}

    return {"reply": "", "outcome": "stay", "audience": "candidate", "state_updates": {}}
