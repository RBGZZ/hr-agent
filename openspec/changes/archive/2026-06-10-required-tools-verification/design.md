## Context

`agent_loop.py:run_skill()` 当前只做 allowlist 校验（工具是否在白名单中），不做 must-call 校验（必调工具是否被调过）。LLM 通过 `finish` 可任意结束循环而不受约束。

## Decisions

### 1. required-tools 声明在 SKILL.md

在 YAML frontmatter 中用 `required-tools` 列表声明，与 `allowed-tools` 并列。格式：
```yaml
required-tools: [tool_a, tool_b:3]
```
`tool_a` = 至少 1 次，`tool_b:3` = 至少 3 次。

**替代方案**：硬编码在代码中。**选择 YAML 声明**：每个阶段的约束属于技能定义的一部分，与 allowed-tools 应放在同一处，修改技能时无需改 Python 代码。

### 2. 校验时机在 finish 分支

LLM 每次调用 `finish` 时，`agent_loop.py` 检查 `required_tools` 的调用次数。未达标时：
1. 构造错误消息："必须先调用以下工具：match_jd（还需 1 次）"
2. 以 `role: "tool"` 注入到 messages 数组
3. `continue` — 不返回，继续循环让 LLM 重试

**替代方案**：在 agent.py 的 turn() 完成后校验。**选择在循环内校验**：LLM 仍在上下文中，能直接修正；事后校验已丢失 LLM 状态。

### 3. interview 阶段的 send_message 最低次数 = 3

3 轮保证至少一问一答的基础交互，LLM 可以超过 3 轮但不可少于 3 轮。

## Risks

- [LLM 在 required 模式下反复调错工具] → 当前 max_iters=10 已有保护，超出后自动 finish(stay)，技能提示词引导正确调用顺序
- [简单打招呼也被强制调工具] → screen 的 required-tools 是 get_candidate_resume + match_jd，只在 finish(pass/fail) 时触发校验。finish(stay) 不检查——因为 stay 不推进阶段，无需完成业务逻辑

## Design note: stay 不校验

`required-tools` 只在 outcome ≠ "stay" 时校验。`stay` 表示"本轮还在沟通中，不需要推进"，因此不应强制要求完成所有业务工具。这解决了"简单打招呼也被强制调工具"的问题。
