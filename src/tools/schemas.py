"""Compatibility re-export for tool schemas.

Agent-side code must import `tool_schemas` directly to avoid importing local tool
implementations through the `tools` package.
"""
from tool_schemas import FINISH_TOOL, TOOL_SCHEMA_MAP, to_openai_tools

__all__ = ["FINISH_TOOL", "TOOL_SCHEMA_MAP", "to_openai_tools"]
