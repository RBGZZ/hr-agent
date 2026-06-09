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
