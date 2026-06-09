import pytest
from tools import get_tool_registry
import tools.communication  # noqa: F401  (trigger @tool registration)


@pytest.mark.asyncio
async def test_send_offer_and_rejection_registered_and_run():
    reg = get_tool_registry()
    assert "send_offer" in reg.list_all()
    assert "send_rejection" in reg.list_all()
    r = await reg.execute("send_offer", candidate_id="resume_01", content="恭喜，offer 内容")
    assert r.status == "ok"
    r2 = await reg.execute("send_rejection", candidate_id="resume_01", content="很遗憾，拒信内容")
    assert r2.status == "ok"
