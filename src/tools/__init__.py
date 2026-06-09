"""Tool system — unified registry + @tool decorator + CandidateStore."""
from tools.base import ToolResult, ToolCall
from tools.registry import ToolRegistry

_registry: ToolRegistry | None = None


def get_tool_registry() -> ToolRegistry:
    global _registry
    if _registry is None:
        _registry = ToolRegistry()
    return _registry


def tool(name: str, description: str = "", tags: list[str] | None = None):
    """Decorator: register a function as a tool in the global registry."""
    def decorator(func):
        class ToolWrapper:
            async def execute(self, **kwargs) -> ToolResult:
                return await func(**kwargs)
        get_tool_registry().register(name, ToolWrapper(), tags=tags)
        return func
    return decorator


# Auto-import tool modules to trigger @tool registration
import tools.candidates       # noqa: E402
import tools.communication    # noqa: E402
import tools.resume           # noqa: E402
import tools.interview        # noqa: E402
import tools.pipeline         # noqa: E402

