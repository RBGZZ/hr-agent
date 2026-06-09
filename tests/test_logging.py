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


class TestNodeLogging:
    """验证各节点日志格式正确."""

    @pytest.mark.asyncio
    async def test_entry_node_logs(self, caplog):
        """EntryNode 应输出 entry 事件日志."""
        from graph.nodes.entry import entry_node
        from graph.state import AgentState

        caplog.set_level(logging.INFO)
        state: AgentState = {
            "candidate_id": "c001",
            "last_hr_input": "测试输入",
            "conversation": [],
        }
        await entry_node(state)

        records = [r for r in caplog.records if r.name == "graph.entry"]
        assert len(records) >= 1
        assert records[0].event == "entry"
        assert records[0].candidate_id == "c001"

    @pytest.mark.asyncio
    async def test_scene_router_logs(self, caplog):
        """SceneRouter 应输出 scene_routed 事件日志."""
        from graph.nodes.scene_router import scene_router_node
        from graph.state import AgentState

        caplog.set_level(logging.INFO)
        state: AgentState = {
            "candidate_id": "c002",
            "current_stage": "resume_screening",
            "conversation": [{"role": "hr", "content": "帮我分析简历"}],
        }
        await scene_router_node(state)

        records = [r for r in caplog.records if r.name == "graph.scene_router"]
        assert len(records) >= 1
        assert records[0].event == "scene_routed"
        assert hasattr(records[0], "scene")

    @pytest.mark.asyncio
    async def test_message_workflow_logs(self, caplog):
        """MessageWorkflow 应输出日志."""
        from graph.nodes.workflows.message_workflow import message_workflow_node
        from graph.state import AgentState
        caplog.set_level(logging.INFO)
        state: AgentState = {"candidate_id": "resume_01", "last_hr_input": "你好"}
        await message_workflow_node(state)
        records = [r for r in caplog.records if r.name == "graph.message_workflow"]
        assert len(records) >= 1
        assert records[0].event == "message_sent"

    @pytest.mark.asyncio
    async def test_resume_score_logs(self, caplog):
        """ResumeScore 在评分时输出日志."""
        from graph.nodes.scores.resume_score import resume_score_node
        from graph.state import AgentState
        caplog.set_level(logging.INFO)
        state: AgentState = {
            "current_stage": "resume_screening",
            "tool_results": {"get_candidate_resume": {"parsed": {"skills": ["Java"]}}},
            "scores": {}, "conversation": [],
        }
        await resume_score_node(state)
        records = [r for r in caplog.records if r.name == "graph.resume_score"]
        assert len(records) >= 1
        assert records[0].event == "resume_scored"
        assert hasattr(records[0], "score")

    @pytest.mark.asyncio
    async def test_response_node_logs(self, caplog):
        """ResponseNode 输出 response_generated 事件."""
        from graph.nodes.response import response_node
        from graph.state import AgentState

        caplog.set_level(logging.INFO)
        state: AgentState = {
            "candidate_id": "c006",
            "candidate_name": "张三",
            "current_stage": "resume_screening",
            "detected_scene": "resume_screen",
            "scores": {},
            "tool_results": {},
            "needs_hr_confirm": False,
        }
        await response_node(state)

        records = [r for r in caplog.records if r.name == "graph.response"]
        assert len(records) >= 1
        assert records[0].event == "response_generated"
        assert hasattr(records[0], "response_len")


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
