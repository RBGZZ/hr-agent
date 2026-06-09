"""ToolRegistry — unified tool registration and invocation."""
import time
import asyncio
from tools.base import ToolResult, ToolCall


class ToolRegistry:
    def __init__(self):
        self._tools: dict = {}
        self._tags: dict[str, list[str]] = {}

    def register(self, name: str, instance, tags: list[str] | None = None):
        self._tools[name] = instance
        if tags:
            self._tags[name] = tags

    def get(self, name: str):
        if name not in self._tools:
            raise KeyError(f"Tool not found: {name}")
        return self._tools[name]

    def list_all(self) -> list[str]:
        return list(self._tools.keys())

    def list_by_tag(self, tag: str) -> list[str]:
        return [n for n, ts in self._tags.items() if tag in ts]

    async def execute(self, name: str, **params) -> ToolResult:
        tool = self.get(name)
        start = time.time()
        try:
            result = await tool.execute(**params)
        except Exception as e:
            return ToolResult.err(str(e))
        elapsed = round((time.time() - start) * 1000)
        if isinstance(result, ToolResult):
            result.duration_ms = elapsed
            return result
        return ToolResult.ok(result if isinstance(result, dict) else {"value": result},
                             duration_ms=elapsed)

    async def batch_execute(self, calls: list[ToolCall]) -> list[ToolResult]:
        return await asyncio.gather(*[
            self.execute(c.name, **c.params) for c in calls
        ])
