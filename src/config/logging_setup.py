"""日志系统配置 — 双通道：控制台 + 审计文件 (JSON Lines)."""
import logging
import json
import sys
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional

# 自定义审计日志级别 (高于 WARNING，低于 ERROR)
AUDIT = 35
logging.addLevelName(AUDIT, "AUDIT")

_CONSOLE_FORMAT = "%(asctime)s [%(levelname)s] %(name)s | %(message)s"

_log_initialized = False


def _json_lines_formatter(record: logging.LogRecord) -> str:
    """审计文件格式：每行一个 JSON 对象."""
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "level": record.levelname,
        "logger": record.name,
        "msg": record.getMessage(),
    }
    # 合并 extra 字段
    for key in ("event", "candidate_id", "hr_id", "stage", "scene",
                "confidence", "intent", "tools", "score", "response_len",
                "needs_confirm", "action_summary", "content_preview"):
        val = getattr(record, key, None)
        if val is not None and val != "":
            payload[key] = val
    # 异常信息
    if record.exc_info and record.exc_info[1]:
        payload["error"] = str(record.exc_info[1])
    return json.dumps(payload, ensure_ascii=False)


class AuditHandler(logging.FileHandler):
    """审计文件 Handler — 使用 JSON Lines 格式化，记录所有 INFO+ 事件."""
    def __init__(self, filepath: Path):
        filepath.parent.mkdir(parents=True, exist_ok=True)
        super().__init__(str(filepath), encoding="utf-8")
        self.setLevel(logging.INFO)  # 审计文件记录所有 INFO+ 事件
        self.setFormatter(logging.Formatter(fmt=""))  # 不使用标准格式

    def emit(self, record: logging.LogRecord):
        try:
            msg = _json_lines_formatter(record)
            with open(self.baseFilename, "a", encoding="utf-8") as f:
                f.write(msg + "\n")
                f.flush()
        except Exception:
            self.handleError(record)


class KeyValueFormatter(logging.Formatter):
    """控制台格式化器 — 将 extra 字典展开为 key=value 对."""
    def format(self, record: logging.LogRecord) -> str:
        msg = super().format(record)
        extras = []
        skip = {"name", "msg", "args", "levelname", "levelno",
                "pathname", "filename", "module", "exc_info",
                "exc_text", "stack_info", "created", "msecs",
                "relativeCreated", "thread", "threadName",
                "process", "processName", "message", "asctime"}
        for key, val in sorted(record.__dict__.items()):
            if key.startswith("_") or key in skip:
                continue
            extras.append(f"{key}={val}")
        if extras:
            msg += " | " + " ".join(extras)
        return msg


_logger_cache: dict[str, logging.Logger] = {}


def setup_logging(settings: dict) -> logging.Logger:
    """根据 settings.yaml 的 logging 节配置日志系统。

    应在 CLI / Web Server 启动时调用一次。
    """
    global _log_initialized

    log_config = settings.get("logging", {})
    level_str = log_config.get("level", "INFO")
    audit_path_str = log_config.get("audit_log_path", "logs/audit.jsonl")
    console_enabled = log_config.get("console_enabled", True)

    level = getattr(logging, level_str.upper(), logging.INFO)

    root = logging.getLogger()
    root.setLevel(min(level, AUDIT))  # 允许 AUDIT 级别通过
    if root.handlers:
        root.handlers.clear()

    # ── 控制台 Handler ──
    if console_enabled:
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setLevel(level)
        console_fmt = KeyValueFormatter(_CONSOLE_FORMAT)
        console_handler.setFormatter(console_fmt)
        root.addHandler(console_handler)

    # ── 审计文件 Handler ──
    project_root = Path(__file__).parent.parent.parent
    audit_path = project_root / audit_path_str
    audit_handler = AuditHandler(audit_path)
    root.addHandler(audit_handler)

    _log_initialized = True

    logger = get_logger("core")
    logger.info("logging_initialized", extra={
        "event": "logging_initialized",
        "level": level_str,
        "audit_path": str(audit_path),
    })
    return root


def get_logger(name: str) -> logging.Logger:
    """获取模块级 logger."""
    if name in _logger_cache:
        return _logger_cache[name]
    logger = logging.getLogger(name)
    _logger_cache[name] = logger
    return logger


def audit(logger: logging.Logger, msg: str, **extra):
    """记录审计事件（AUDIT 级别）."""
    logger.log(AUDIT, msg, extra=extra)


def is_initialized() -> bool:
    return _log_initialized
