import json
from pathlib import Path

import pytest


def test_backup_store_writes_utf8_json_atomically(tmp_path, monkeypatch):
    from agent_client import backup
    from agent_client.backup import BackupStore

    replace_calls = []
    original_replace = backup.os.replace

    def spy_replace(src, dst):
        replace_calls.append((src, dst))
        return original_replace(src, dst)

    monkeypatch.setattr(backup.os, "replace", spy_replace)

    store = BackupStore(root=tmp_path)
    store.write(
        "resume_01",
        "get_candidate_resume",
        {"resume_text": "张三，Java 工程师"},
    )

    path = tmp_path / "resume_01" / "backup" / "resume.json"
    assert path.exists()
    body = json.loads(path.read_text(encoding="utf-8"))
    assert body["data"]["resume_text"] == "张三，Java 工程师"
    assert body["source"] == "platform"
    assert body["tool_name"] == "get_candidate_resume"
    assert "backed_up_at" in body
    assert replace_calls == [(str(path) + ".tmp", path)]
    assert not Path(str(path) + ".tmp").exists()


def test_backup_store_maps_platform_data_tools(tmp_path):
    from agent_client.backup import BackupStore

    store = BackupStore(root=tmp_path)
    cases = {
        "get_candidate_state": "candidate_profile.json",
        "get_candidate_resume": "resume.json",
        "get_conversation_history": "conversation_history.json",
        "match_jd": "match.json",
        "get_target_jd": "jd.json",
        "get_interview_feedback": "interview_records.json",
    }

    for tool_name, filename in cases.items():
        store.write("resume_02", tool_name, {"tool": tool_name})
        assert (tmp_path / "resume_02" / "backup" / filename).exists()


def test_backup_store_ignores_non_candidate_data_tool(tmp_path):
    from agent_client.backup import BackupStore

    store = BackupStore(root=tmp_path)
    store.write("resume_01", "send_message", {"sent": True})

    assert not (tmp_path / "resume_01" / "backup" / "send_message.json").exists()


def test_backup_store_ignores_missing_candidate_id(tmp_path):
    from agent_client.backup import BackupStore

    store = BackupStore(root=tmp_path)
    store.write("", "get_candidate_resume", {"resume_text": "empty cid"})

    assert not (tmp_path / "backup" / "resume.json").exists()


@pytest.mark.asyncio
async def test_http_tool_executor_always_calls_platform_and_writes_backup(tmp_path):
    import httpx
    from agent_client.tool_http import HttpToolExecutor

    calls = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "data": {"resume_text": "李四，Python 工程师"},
                "summary": "resume fetched",
                "duration_ms": 3,
            },
        )

    transport = httpx.MockTransport(handler)
    executor = HttpToolExecutor(
        base_url="http://platform.test",
        backup_root=tmp_path,
        client=httpx.AsyncClient(transport=transport),
    )

    await executor.execute("get_candidate_resume", candidate_id="resume_03")
    await executor.execute("get_candidate_resume", candidate_id="resume_03")
    await executor.close()

    assert len(calls) == 2
    path = tmp_path / "resume_03" / "backup" / "resume.json"
    assert json.loads(path.read_text(encoding="utf-8"))["data"]["resume_text"] == "李四，Python 工程师"


@pytest.mark.asyncio
async def test_http_tool_executor_does_not_backup_non_ok_or_missing_candidate_id(tmp_path):
    import httpx
    from agent_client.tool_http import HttpToolExecutor

    responses = [
        {
            "status": "ok",
            "data": {"resume_text": "no candidate"},
            "summary": "",
            "duration_ms": 1,
        },
        {
            "status": "error",
            "data": {"error": "not found"},
            "summary": "",
            "duration_ms": 1,
        },
    ]

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=responses.pop(0))

    executor = HttpToolExecutor(
        base_url="http://platform.test",
        backup_root=tmp_path,
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    await executor.execute("get_candidate_resume")
    await executor.execute("get_candidate_resume", candidate_id="resume_04")
    await executor.close()

    assert not (tmp_path / "backup" / "resume.json").exists()
    assert not (tmp_path / "resume_04" / "backup" / "resume.json").exists()


@pytest.mark.asyncio
async def test_http_tool_executor_normalizes_trailing_base_url_slash(tmp_path):
    import httpx
    from agent_client.tool_http import HttpToolExecutor

    paths = []

    async def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return httpx.Response(200, json={"status": "ok", "data": {}, "summary": "", "duration_ms": 1})

    executor = HttpToolExecutor(
        base_url="http://platform.test/",
        backup_root=tmp_path,
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    await executor.execute("get_candidate_state", candidate_id="resume_05")
    await executor.close()

    assert paths == ["/api/tools/get_candidate_state"]


@pytest.mark.asyncio
async def test_http_tool_executor_uses_resume_id_for_match_backup(tmp_path):
    import httpx
    from agent_client.tool_http import HttpToolExecutor

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "data": {"overall_score": 88},
                "summary": "matched",
                "duration_ms": 2,
            },
        )

    executor = HttpToolExecutor(
        base_url="http://platform.test",
        backup_root=tmp_path,
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    await executor.execute("match_jd", resume_id="resume_06", jd_id="jd_01")
    await executor.close()

    path = tmp_path / "resume_06" / "backup" / "match.json"
    assert json.loads(path.read_text(encoding="utf-8"))["data"]["overall_score"] == 88


@pytest.mark.asyncio
async def test_http_tool_executor_backs_up_interview_feedback_with_candidate_id(tmp_path):
    import httpx
    from agent_client.tool_http import HttpToolExecutor

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "data": {"candidate_id": "resume_07", "ratings": {"overall": 4}},
                "summary": "feedback loaded",
                "duration_ms": 2,
            },
        )

    executor = HttpToolExecutor(
        base_url="http://platform.test",
        backup_root=tmp_path,
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )

    await executor.execute("get_interview_feedback", candidate_id="resume_07", interview_id="int_01")
    await executor.close()

    path = tmp_path / "resume_07" / "backup" / "interview_records.json"
    assert json.loads(path.read_text(encoding="utf-8"))["data"]["ratings"]["overall"] == 4
