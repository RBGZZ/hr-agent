import pytest
from llm.mock import MockLLMProvider
from llm.deepseek import DeepSeekProvider


@pytest.mark.asyncio
async def test_mock_tool_use_finishes():
    action = await MockLLMProvider().tool_use([{"role": "system", "content": "x"}], ["send_message"])
    assert action["type"] == "finish"


# --- minimal fakes for the OpenAI-compatible client ---
class _Fn:
    def __init__(self, name, args): self.name = name; self.arguments = args
class _TC:
    def __init__(self, name, args, tc_id=""): self.function = _Fn(name, args); self.id = tc_id
class _Msg:
    def __init__(self, tool_calls=None, content=None): self.tool_calls = tool_calls; self.content = content
class _Resp:
    def __init__(self, msg): self.choices = [type("C", (), {"message": msg})()]
class _Completions:
    def __init__(self, resp): self._resp = resp
    async def create(self, **kw): return self._resp
class _Client:
    def __init__(self, resp): self.chat = type("Ch", (), {"completions": _Completions(resp)})()


@pytest.mark.asyncio
async def test_deepseek_tool_use_returns_tool_call():
    p = DeepSeekProvider(api_key="x")
    p._client = _Client(_Resp(_Msg(tool_calls=[_TC("match_jd", '{"resume_id":"c1","jd_id":"jd_01"}')])))
    action = await p.tool_use([{"role": "system", "content": "s"}], ["match_jd"])
    assert action == {"type": "tool_call", "name": "match_jd",
                      "arguments": {"resume_id": "c1", "jd_id": "jd_01"},
                      "tool_call_id": ""}


@pytest.mark.asyncio
async def test_deepseek_tool_use_finish():
    p = DeepSeekProvider(api_key="x")
    p._client = _Client(_Resp(_Msg(tool_calls=[_TC("finish", '{"outcome":"pass","reply":"ok"}')])))
    action = await p.tool_use([{"role": "system", "content": "s"}], ["match_jd"])
    assert action["type"] == "finish" and action["outcome"] == "pass" and action["reply"] == "ok"


@pytest.mark.asyncio
async def test_deepseek_tool_use_plain_content_wraps_finish():
    p = DeepSeekProvider(api_key="x")
    p._client = _Client(_Resp(_Msg(tool_calls=None, content="你好")))
    action = await p.tool_use([{"role": "system", "content": "s"}], [])
    assert action["type"] == "finish" and action["reply"] == "你好"
