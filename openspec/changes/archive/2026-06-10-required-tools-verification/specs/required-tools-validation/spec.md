# required-tools-validation Specification

## Purpose
finish 前校验当前技能的 required-tools 调用次数是否达标，未达标则拒绝 finish 并引导 LLM 补调。

## ADDED Requirements

### Requirement: SKILL.md 支持 required-tools 声明

技能的 YAML frontmatter SHALL 支持可选字段 `required-tools`，格式为 `[tool_name]` 或 `[tool_name:N]`（N = 最低调用次数，默认 1）。`Skill` dataclass SHALL 新增 `required_tools: dict` 字段记录解析结果。

#### Scenario: 解析无次数的必调工具
- **WHEN** SKILL.md 声明 `required-tools: [match_jd, send_message]`
- **THEN** Skill.required_tools SHALL 为 `{"match_jd": 1, "send_message": 1}`

#### Scenario: 解析有次数的必调工具
- **WHEN** SKILL.md 声明 `required-tools: [send_message:3]`
- **THEN** Skill.required_tools SHALL 为 `{"send_message": 3}`

### Requirement: finish 前校验必调工具

当 LLM 调用 `finish(outcome)` 且 `outcome ≠ "stay"` 时，系统 SHALL 检查该技能的 `required_tools` 中每个工具是否达到最低调用次数。未达标 SHALL 拒绝 finish，注入错误消息到对话历史，继续循环。

#### Scenario: 必调工具达标，允许 finish
- **WHEN** screen 技能 required_tools = `{match_jd: 1}`，且 LLM 已调用 match_jd 1 次
- **THEN** finish(pass) SHALL 被接受，正常返回

#### Scenario: 必调工具未达标，拒绝 finish
- **WHEN** screen 技能 required_tools = `{match_jd: 1}`，但 LLM 尚未调用 match_jd
- **THEN** finish(pass) SHALL 被拒绝
- **AND** SHALL 注入错误消息 "必须先调用 match_jd（还需 1 次）"
- **AND** 循环 SHALL 继续

#### Scenario: stay 不校验
- **WHEN** LLM 调用 `finish(outcome="stay")`
- **THEN** 不校验 required-tools，直接接受

### Requirement: interview 强制多轮对话

interview 技能 SHALL 声明 `required-tools: [get_candidate_resume, send_message:3, save_score]`。SHALL 要求至少 3 次 send_message 调用，确保 Agent 与候选人至少完成 3 轮面试问答。

#### Scenario: 面试对话不足被拒绝
- **WHEN** interview 技能中 LLM 只调了 get_candidate_resume 和 save_score，未达 send_message:3
- **THEN** finish(pass) SHALL 被拒绝
- **AND** SHALL 引导 LLM 补调 send_message
