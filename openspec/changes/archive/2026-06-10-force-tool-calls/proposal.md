## Why

DeepSeek 在 `tool_choice="auto"` 模式频繁跳过工具调用直接 `finish()`，导致 screen/pre_interview/interview 阶段空转到底，无对话、无评分、无通知。必须从 API 层面强制每轮至少调用一个工具。

## What Changes

- **BREAKING** DeepSeek provider 的 `tool_choice` 从 `"auto"` 改为 `"required"`：LLM 每轮必须选择一个工具（含 finish），不能再空返回
- MockLLMProvider 不变（它本身不调真实 API）

## Capabilities

### New Capabilities
- `forced-tool-use`: LLM 必须至少调用一个工具，不能直接跳过工具做 finish。finish 本身仍是合法工具，但提示词引导 LLM 先执行业务工具再 finish

### Modified Capabilities
- `skill-system`: LLM 工具使用循环的行为从"可选调用"变为"必须调用"。不影响工具白名单逻辑和技能定义

## Impact

- `src/llm/deepseek.py:167` — `tool_choice` 参数从 `"auto"` → `"required"`
