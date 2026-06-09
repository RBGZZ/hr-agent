"""Scriptable mock tool-use provider — the deterministic seam for testing the agent
loop without a live LLM. Returns a pre-programmed sequence of actions.

Each action is a dict:
  {"type": "tool_call", "name": <tool>, "arguments": {...}}
  {"type": "finish", "outcome": "stay|advance|pass|fail", "reply": ..., "audience": ...}

The real DeepSeek provider implements `tool_use` via OpenAI-compatible function calling.
"""


class ScriptedProvider:
    def __init__(self, script):
        self._script = list(script)

    async def tool_use(self, messages, tools):
        if not self._script:
            return {"type": "finish", "outcome": "stay"}
        return self._script.pop(0)
