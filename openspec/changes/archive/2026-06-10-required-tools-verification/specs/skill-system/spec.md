# skill-system Delta Specification

## MODIFIED Requirements

### Requirement: 官方 SKILL.md 格式技能

每个技能 SHALL 是 `src/skills/<name>/` 目录下的一个 `SKILL.md`，含 YAML frontmatter（必填 `name`、`description`，可选 `allowed-tools`、`required-tools`）+ Markdown 正文。`required-tools` SHALL 为工具名列表，可选后缀 `:N` 指定最低调用次数（默认 1）。

#### Scenario: 解析含 required-tools 的技能文件
- **WHEN** loader 加载含 `required-tools: [get_candidate_resume, send_message:3]` 的 SKILL.md
- **THEN** Skill.required_tools SHALL 为 `{"get_candidate_resume": 1, "send_message": 3}`

### Requirement: 每技能工具限定

Agent 工具循环本轮 SHALL 只暴露当前技能 `allowed-tools` 中列出的工具。非 stay 的 finish SHALL 受 `required-tools` 约束——必调工具未达最低次数 SHALL 拒绝推进。

#### Scenario: 必调工具约束生效
- **WHEN** interview 技能 finish(pass) 但 send_message 调用不足 3 次
- **THEN** finish SHALL 被拒绝
- **AND** LLM SHALL 继续循环补调 send_message
