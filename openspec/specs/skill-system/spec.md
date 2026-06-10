# skill-system Specification

## Purpose
Official-format SKILL.md skills with deterministic stage-based loading, per-skill tool allowlists, shared reference injection, and LLM-driven tool-use loops.

## Requirements
### Requirement: 官方 SKILL.md 格式技能

每个技能 SHALL 是 `src/skills/<name>/` 目录下的一个 `SKILL.md`，含 YAML frontmatter（必填 `name`、`description`，可选 `allowed-tools`）+ Markdown 正文。`name` SHALL 为小写字母/数字/连字符且与目录同名。

#### Scenario: 解析技能文件
- **WHEN** loader 加载 `src/skills/screen/SKILL.md`
- **THEN** SHALL 解析出 `name=screen`、`description`、`allowed-tools` 列表与正文
- **AND** 若 `name` 与目录名不一致 SHALL 报错

### Requirement: 确定性 stage→skill 加载

系统 SHALL 依据 `session.current_stage` 经 `STAGE_SKILL_MAP` 确定性地选择技能加载，SHALL NOT 依赖 LLM 读 `description` 自主发现技能。

#### Scenario: 按阶段加载
- **WHEN** `session.current_stage = "screen"`
- **THEN** 系统 SHALL 加载 `screen` 技能作为本轮系统提示

### Requirement: 每技能工具限定

Agent 工具循环本轮 SHALL 只暴露当前技能 `allowed-tools` 中列出的工具；未列出的工具调用 SHALL 被拒绝。

#### Scenario: 工具白名单生效
- **WHEN** `screen` 技能的 `allowed-tools` 为 `[get_candidate_resume, match_jd]`
- **THEN** 该轮 LLM SHALL 只能调用这两个工具
- **AND** 调用 `schedule_interview` SHALL 被拒绝

### Requirement: 共享 reference 注入

横切知识 SHALL 集中存放于 `src/skills/_shared/references/`；loader 在拼装当前技能上下文时 SHALL 注入相关 reference，各技能正文只引用、不复制其内容。

#### Scenario: 跨阶段答薪资
- **WHEN** 任一技能处理候选人的薪资/福利提问
- **THEN** 其上下文 SHALL 含被注入的共享 FAQ reference，无需在每个 SKILL.md 重复该内容

### Requirement: LLM 工具使用循环

技能激活时，系统 SHALL 以技能正文为系统提示驱动 LLM 自主调用（白名单内）工具，直至技能产出 `finish(outcome)` 收尾。

#### Scenario: 技能自主完成阶段目标
- **WHEN** `interview` 技能收到一份 InterviewRecord
- **THEN** LLM SHALL 自主完成评分并以 `finish(outcome=pass|fail)` 收尾
