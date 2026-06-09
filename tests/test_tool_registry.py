"""ToolRegistry unit tests."""
from tools.base import ToolResult, ToolCall


def test_tool_result_ok():
    r = ToolResult.ok({"score": 82}, summary="score=82")
    assert r.status == "ok"
    assert r.data == {"score": 82}
    assert r.summary == "score=82"


def test_tool_result_err():
    r = ToolResult.err("not found")
    assert r.status == "error"
    assert r.summary == "not found"
    assert r.data == {}


def test_tool_call_creation():
    tc = ToolCall(name="get_candidate_state", params={"candidate_id": "c001"})
    assert tc.name == "get_candidate_state"
    assert tc.params == {"candidate_id": "c001"}


# ── ToolRegistry ──

import pytest
from tools.registry import ToolRegistry


class _FakeTool:
    async def execute(self, **kwargs):
        return ToolResult.ok(kwargs, summary=str(kwargs))


def test_registry_register_and_get():
    reg = ToolRegistry()
    reg.register("test_tool", _FakeTool(), tags=["test"])
    assert reg.get("test_tool") is not None
    assert "test_tool" in reg.list_all()
    assert "test_tool" in reg.list_by_tag("test")


def test_registry_unknown_raises():
    reg = ToolRegistry()
    with pytest.raises(KeyError):
        reg.get("nonexistent")


def test_registry_batch_execute():
    import asyncio
    reg = ToolRegistry()
    reg.register("tool_a", _FakeTool())
    reg.register("tool_b", _FakeTool())
    results = asyncio.run(reg.batch_execute([
        ToolCall("tool_a", {"x": 1}),
        ToolCall("tool_b", {"y": 2}),
    ]))
    assert len(results) == 2
    assert results[0].status == "ok"
    assert results[0].data == {"x": 1}
    assert results[1].data == {"y": 2}


# ── @tool decorator + singleton ──

from tools import tool, get_tool_registry


@pytest.mark.asyncio
async def test_tool_decorator_auto_registers():
    @tool(name="test_decorated", tags=["decorated"])
    async def test_decorated(x: int) -> ToolResult:
        return ToolResult.ok({"x2": x * 2}, summary=f"doubled {x}")

    reg = get_tool_registry()
    assert "test_decorated" in reg.list_all()
    assert "test_decorated" in reg.list_by_tag("decorated")
    result = await reg.execute("test_decorated", x=5)
    assert result.data == {"x2": 10}
    assert result.status == "ok"


def test_get_tool_registry_singleton():
    a = get_tool_registry()
    b = get_tool_registry()
    assert a is b
