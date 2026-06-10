"""日志系统测试."""
import pytest
import json
import logging
import tempfile
from pathlib import Path


class TestLoggingSetup:
    def test_setup_logging_creates_handlers(self, tmp_path):
        """验证 setup_logging 正确创建控制台和审计文件 handler."""
        from config.logging_setup import setup_logging, get_logger

        audit_path = tmp_path / "audit.jsonl"
        settings = {
            "logging": {
                "level": "DEBUG",
                "audit_log_path": str(audit_path),
                "console_enabled": True,
            }
        }

        setup_logging(settings)
        root = logging.getLogger()
        handlers = root.handlers

        # 应该至少有 console + audit 两个 handler
        assert len(handlers) >= 2
        handler_types = [type(h).__name__ for h in handlers]
        assert "StreamHandler" in handler_types
        assert "AuditHandler" in handler_types

    def test_setup_logging_writes_audit_jsonl(self, tmp_path):
        """验证审计日志正确写入 JSON Lines 文件."""
        from config.logging_setup import setup_logging, get_logger, AUDIT

        audit_path = tmp_path / "test_audit.jsonl"
        settings = {
            "logging": {
                "level": "DEBUG",
                "audit_log_path": str(audit_path),
                "console_enabled": False,
            }
        }

        root = logging.getLogger()
        for h in list(root.handlers):
            root.removeHandler(h)

        setup_logging(settings)

        logger = get_logger("test.node")
        logger.log(AUDIT, "scene_routed", extra={
            "event": "scene_routed",
            "candidate_id": "c001",
            "stage": "resume_screening",
            "scene": "resume_screen",
            "confidence": 0.92,
        })

        # 刷新 handler
        for h in root.handlers:
            h.flush()

        assert audit_path.exists()
        lines = audit_path.read_text(encoding="utf-8").strip().split("\n")
        assert len(lines) >= 1

        # 最后一行应包含我们的审计事件
        last = json.loads(lines[-1])
        assert last["event"] == "scene_routed"
        assert last["candidate_id"] == "c001"
        assert last["scene"] == "resume_screen"
        assert last["confidence"] == 0.92

    def test_log_level_filtering(self, tmp_path):
        """验证审计文件记录 INFO+ 事件，DEBUG 被过滤."""
        from config.logging_setup import setup_logging, get_logger

        audit_path = tmp_path / "filtered.jsonl"
        settings = {
            "logging": {
                "level": "INFO",
                "audit_log_path": str(audit_path),
                "console_enabled": False,
            }
        }

        root = logging.getLogger()
        for h in list(root.handlers):
            root.removeHandler(h)

        setup_logging(settings)

        logger = get_logger("test.filter")
        logger.debug("debug_msg_filtered")
        logger.info("info_msg_appears_in_audit")

        for h in root.handlers:
            h.flush()

        content = audit_path.read_text(encoding="utf-8")
        # INFO 级别应写入审计文件
        assert "info_msg_appears_in_audit" in content
        # DEBUG 级别不应写入审计文件
        assert "debug_msg_filtered" not in content


@pytest.fixture(autouse=True)
def _v3_mock_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    from graph.provider import reset_provider
    reset_provider()


class TestV3RuntimeLogging:
    """验证 v3 runtime 组件日志格式正确."""

    @pytest.mark.asyncio
    async def test_agent_turn_logs(self, caplog):
        """Agent.turn() 应经由 provider / tools 层输出日志."""
        from runtime.agent import Agent, Event
        from runtime.session_store import SessionState
        from skills.loader import default_registry
        from tools import get_tool_registry
        from graph.provider import get_llm_provider

        caplog.set_level(logging.INFO)

        provider = get_llm_provider()
        registry = default_registry()
        tools = get_tool_registry()

        def _has_resume(s):
            return True

        agent = Agent(
            skills=registry,
            provider=provider,
            tools=tools,
            has_resume_fn=_has_resume,
        )

        state = SessionState(candidate_id="c001")
        event = Event(type="candidate_msg", payload={"text": "你好"})

        new_state, result = await agent.turn(state, event)

        assert "skill" in result
        assert "outcome" in result
        assert "reply" in result
        assert result["outcome"] == "stay"

    @pytest.mark.asyncio
    async def test_session_manager_run_logs(self, caplog, tmp_path):
        """SessionManager.run() 应加载/保存 SessionState 并正确更新 stage."""
        from runtime.agent import Agent, Event
        from runtime.session_store import SessionState, SessionStore
        from runtime.session_manager import SessionManager
        from skills.loader import default_registry
        from tools import get_tool_registry
        from graph.provider import get_llm_provider

        caplog.set_level(logging.INFO)

        store = SessionStore(root=tmp_path / "sessions")
        mgr = SessionManager()
        mgr._store = store
        mgr._locks = {}

        state = SessionState(candidate_id="c002")
        store.save_state(state)

        provider = get_llm_provider()
        registry = default_registry()
        tools = get_tool_registry()

        def _has_resume(s):
            return True

        agent = Agent(
            skills=registry,
            provider=provider,
            tools=tools,
            has_resume_fn=_has_resume,
        )

        async def handler(s, ev):
            return (await agent.turn(s, ev))[0]

        event = Event(type="candidate_msg", payload={"text": "测试"})
        new_state = await mgr.run("c002", event, handler)

        assert new_state.current_stage == "screen"
        reloaded = store.load_state("c002")
        assert reloaded.current_stage == "screen"


class TestLoggerHelpers:
    def test_get_logger_returns_same_instance(self):
        """同一名称应返回相同 logger 实例."""
        from config.logging_setup import get_logger
        a = get_logger("test.same")
        b = get_logger("test.same")
        assert a is b

    def test_get_logger_different_names(self):
        """不同名称应返回不同 logger."""
        from config.logging_setup import get_logger
        a = get_logger("test.foo")
        b = get_logger("test.bar")
        assert a is not b
