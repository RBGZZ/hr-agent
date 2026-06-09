import asyncio
import pytest
from runtime.session_manager import SessionManager


@pytest.mark.asyncio
async def test_same_session_serialized(tmp_path):
    sm = SessionManager(root=tmp_path)
    order = []

    async def handler(state, event):
        order.append(("enter", event))
        await asyncio.sleep(0.02)
        order.append(("exit", event))
        return state

    await asyncio.gather(sm.run("c1", "A", handler), sm.run("c1", "B", handler))
    # no interleaving within a session: each enter immediately followed by its own exit
    assert order[0][0] == "enter"
    assert order[1] == ("exit", order[0][1])
    assert order[2][0] == "enter"
    assert order[3] == ("exit", order[2][1])


@pytest.mark.asyncio
async def test_different_sessions_parallel(tmp_path):
    sm = SessionManager(root=tmp_path)
    active = {"n": 0, "max": 0}

    async def handler(state, event):
        active["n"] += 1
        active["max"] = max(active["max"], active["n"])
        await asyncio.sleep(0.02)
        active["n"] -= 1
        return state

    await asyncio.gather(sm.run("c1", "x", handler), sm.run("c2", "x", handler))
    assert active["max"] == 2   # ran in parallel


@pytest.mark.asyncio
async def test_sessions_isolated(tmp_path):
    sm = SessionManager(root=tmp_path)

    async def set_stage(state, event):
        state.current_stage = "screen"
        state.scores["x"] = {"score": 1}
        return state

    await sm.run("c1", None, set_stage)
    from runtime.session_store import SessionStore
    c2 = SessionStore(root=tmp_path).load_state("c2")
    assert c2.current_stage == "communicate" and c2.scores == {}   # untouched
