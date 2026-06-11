"""LLM tool-use agent loop. The active skill's body is the system prompt; tools are
restricted to the skill's allowed-tools (allowlist enforced here). The loop runs until
the model emits a `finish` action, then returns a structured result.
"""
import json
from datetime import datetime, timezone


def _log(kind: str, label: str, payload: dict | None = None) -> dict:
    return {
        "ts": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "label": label,
        "payload": payload or {},
    }


def _preview(value, limit: int = 1200):
    text = json.dumps(value, ensure_ascii=False, default=str)
    if len(text) <= limit:
        return value
    return {"preview": text[:limit], "truncated": True}


async def run_skill(skill, ctx, provider, registry, max_iters: int = 10, allowed_tools=None, required_tools=None, http_executor=None) -> dict:
    messages = [{"role": "system", "content": skill.body}]
    if ctx:
        messages.append({"role": "user", "content": str(ctx)})
    allowed = set(allowed_tools if allowed_tools is not None else skill.allowed_tools)
    tool_calls: list[dict] = []
    required = required_tools if required_tools is not None else getattr(skill, "required_tools", {})
    work_log: list[dict] = [
        _log("loop_start", "Start skill tool-use loop", {
            "skill": getattr(skill, "name", ""),
            "allowed_tools": sorted(allowed),
            "required_tools": required,
        })
    ]

    for _ in range(max_iters):
        action = await provider.tool_use(messages, list(allowed))
        atype = action.get("type")
        work_log.append(_log("model_action", f"Model emitted {atype or 'unknown'}", {
            "action_type": atype,
            "tool_name": action.get("name", ""),
            "outcome": action.get("outcome", ""),
        }))

        if atype == "tool_call":
            name = action.get("name")
            if name not in allowed:                       # allowlist enforced
                work_log.append(_log("guard", "Rejected disallowed tool call", {
                    "name": name,
                    "allowed_tools": sorted(allowed),
                }))
                messages.append({"role": "tool", "name": name,
                                 "content": f"ERROR: tool {name} not allowed in this skill"})
                continue
            tool_calls.append({
                "name": name,
                "arguments": action.get("arguments", {}),
            })
            work_log.append(_log("tool_call", f"Call tool {name}", {
                "name": name,
                "arguments": _preview(action.get("arguments", {})),
            }))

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

            if http_executor is not None:
                result = await http_executor.execute(name, **action.get("arguments", {}))
                data = result.get("data", {})
                tool_calls[-1]["result_summary"] = result.get("summary", "")
                tool_calls[-1]["result_status"] = result.get("status", "error")
            else:
                res = await registry.execute(name, **action.get("arguments", {}))
                data = res.data if hasattr(res, "data") else res
                tool_calls[-1]["result_summary"] = res.summary
                tool_calls[-1]["result_status"] = res.status
            work_log.append(_log("tool_result", f"Tool {name} returned {tool_calls[-1]['result_status']}", {
                "name": name,
                "status": tool_calls[-1]["result_status"],
                "summary": tool_calls[-1]["result_summary"],
                "data": _preview(data),
            }))
            messages.append({"role": "tool", "tool_call_id": tc_id, "content": str(data)})
            continue

        if atype == "finish":
            outcome = action.get("outcome", "stay")
            # Required-tools check: only for non-stay outcomes (stay = still chatting, no gate)
            if outcome != "stay" and required:
                counts = {}
                for tc in tool_calls:
                    n = tc.get("name", "") if isinstance(tc, dict) else tc
                    counts[n] = counts.get(n, 0) + 1
                missing = []
                for tool_name, min_count in required.items():
                    if counts.get(tool_name, 0) < min_count:
                        need = min_count - counts.get(tool_name, 0)
                        missing.append(f"{tool_name}（还需 {need} 次）")
                if missing:
                    work_log.append(_log("guard", "Required tools missing", {
                        "missing": missing,
                        "outcome": outcome,
                    }))
                    # OpenAI requires: assistant(tool_calls) → tool(result) paired.
                    # Inject the finish assistant message first, then the error response.
                    tc_id = action.get("tool_call_id", "")
                    messages.append({
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{
                            "id": tc_id,
                            "type": "function",
                            "function": {
                                "name": "finish",
                                "arguments": json.dumps({"outcome": outcome, "reply": action.get("reply", ""), "audience": action.get("audience", "candidate")}, ensure_ascii=False),
                            },
                        }],
                    })
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc_id,
                        "content": f"错误：必须先调用以下工具才能 finish({outcome})：{'、'.join(missing)}。请继续调用未完成的工具。",
                    })
                    continue
            work_log.append(_log("finish", "Finish turn", {
                "outcome": outcome,
                "audience": action.get("audience", "candidate"),
                "reply_preview": (action.get("reply", "") or "")[:200],
            }))
            return {"reply": action.get("reply", ""),
                    "outcome": outcome,
                    "audience": action.get("audience", "candidate"),
                    "state_updates": action.get("state_updates", {}),
                    "tool_calls": tool_calls,
                    "work_log": work_log}

    return {"reply": "", "outcome": "stay", "audience": "candidate", "state_updates": {},
            "tool_calls": tool_calls,
            "work_log": work_log + [_log("finish", "Max iterations reached", {"outcome": "stay"})]}
