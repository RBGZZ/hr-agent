"""Tool base types."""
from dataclasses import dataclass, field


@dataclass
class ToolCall:
    """A pending tool invocation."""
    name: str
    params: dict = field(default_factory=dict)


@dataclass
class ToolResult:
    """Standardized tool execution result."""
    status: str  # "ok" | "error"
    data: dict = field(default_factory=dict)
    summary: str = ""
    duration_ms: int = 0

    @classmethod
    def ok(cls, data: dict, summary: str = "", duration_ms: int = 0) -> "ToolResult":
        return cls(status="ok", data=data, summary=summary, duration_ms=duration_ms)

    @classmethod
    def err(cls, msg: str) -> "ToolResult":
        return cls(status="error", summary=msg)
