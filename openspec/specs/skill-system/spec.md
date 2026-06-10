# skill-system Specification

## Purpose
Official-format SKILL.md skills with deterministic stage-based loading, per-skill tool allowlists, required-tools validation, shared reference injection, and LLM-driven tool-use loops.

## Requirements
### Requirement: 官方 SKILL.md 格式技能

每个技能 SHALL 是 `src/skills/<name>/` 目录下的一个 `SKILL.md`，含 YAML frontmatter（必填 `name`、`description`，可选 `allowed-tools`、`required-tools`）+ Markdown 正文。`name` SHALL 为小写字母/数字/连字符且与目录同名。`required-tools` SHALL 为工具名列表，可选后缀 `:N` 指定最低调用次数（默认 1）。

#### Scenario: 解析技能文件
- **WHEN** loader 加载 `src/skills/screen/SKILL.md`
- **THEN** SHALL 解析出 `name=screen`、`description`、`allowed-tools` 列表、`required-tools` 字典与正文
- **AND** 若 `name` 与目录名不一致 SHALL 报错

#### Scenario: 解析含 required-tools 的技能文件
- **WHEN** loader 加载含 `required-tools: [get_candidate_resume, send_message:3]` 的 SKILL.md
- **THEN** Skill.required_tools SHALL 为 `{"get_candidate_resume": 1, "send_message": 3}`

### Requirement: 确定性 stage→skill 加载

系统 SHALL 依据 `session.current_stage` 经 `STAGE_SKILL_MAP` 确定性地选择技能加载。映射 SHALL 为：`screen` → `screen`、`pre_interview` → `pre_interview`、`interview` → `interview`、`decide` → `decide`。

#### Scenario: 按阶段加载 screen
- **WHEN** `session.current_stage = "screen"`
- **THEN** 系统 SHALL 加载 `screen` 技能作为本轮系统提示

#### Scenario: 按阶段加载 pre_interview
- **WHEN** `session.current_stage = "pre_interview"`
- **THEN** 系统 SHALL 加载 `pre_interview` 技能作为本轮系统提示

### Requirement: 每技能工具限定

Agent 工具循环本轮 SHALL 只暴露当前技能 `allowed-tools` 中列出的工具。非 stay 的 finish SHALL 受 `required-tools` 约束——必调工具未达最低次数 SHALL 拒绝推进。各技能工具列表 SHALL 为：
- screen: `[send_message, get_candidate_resume, match_jd]`
- pre_interview: `[send_message, schedule_interview, get_conversation_history]`
- interview: `[send_message, get_candidate_resume, save_score]`
- decide: `[]`

#### Scenario: screen 工具白名单
- **WHEN** `screen` 技能被激活
- **THEN** LLM SHALL 只能调用 send_message、get_candidate_resume、match_jd 三个工具

#### Scenario: interview 工具白名单
- **WHEN** `interview` 技能被激活
- **THEN** LLM SHALL 只能调用 send_message、get_candidate_resume、save_score 三个工具
- **AND** 调用 `get_interview_feedback` 或 `schedule_interview` SHALL 被拒绝

#### Scenario: 必调工具约束生效
- **WHEN** interview 技能 finish(pass) 但 send_message 调用不足 3 次
- **THEN** finish SHALL 被拒绝
- **AND** LLM SHALL 继续循环补调 send_message

### Requirement: 共享 reference 注入

横切知识 SHALL 集中存放于 `src/skills/_shared/references/`；loader 在拼装当前技能上下文时 SHALL 注入相关 reference，各技能正文只引用、不复制其内容。

#### Scenario: 跨阶段答薪资
- **WHEN** 任一技能处理候选人的薪资/福利提问
- **THEN** 其上下文 SHALL 含被注入的共享 FAQ reference，无需在每个 SKILL.md 重复该内容

### Requirement: LLM 工具使用循环

技能激活时，系统 SHALL 以技能正文为系统提示驱动 LLM 自主调用（白名单内）工具，直至技能产出 `finish(outcome)` 收尾。

#### Scenario: 技能自主完成阶段目标
- **WHEN** `interview` 技能被激活
- **THEN** LLM SHALL 先调用 `send_message`、`get_candidate_resume`、`save_score` 等业务工具
- **AND** 完成后以 `finish(outcome=pass|fail)` 收尾
