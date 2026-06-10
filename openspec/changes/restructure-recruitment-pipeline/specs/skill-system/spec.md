# skill-system Delta Specification

## REMOVED Requirements

### Requirement: communicate 技能移除

**Reason**: communicate 阶段已合并入 screen 阶段。

**Migration**: 删除 `src/skills/communicate/` 目录。`STAGE_SKILL_MAP` 移除 `"communicate"` 映射项。

## MODIFIED Requirements

### Requirement: 确定性 stage→skill 加载

系统 SHALL 依据 `session.current_stage` 经 `STAGE_SKILL_MAP` 确定性地选择技能加载。映射 SHALL 为：`screen` → `screen`、`pre_interview` → `pre_interview`、`interview` → `interview`、`decide` → `decide`。

#### Scenario: 按阶段加载 screen
- **WHEN** `session.current_stage = "screen"`
- **THEN** 系统 SHALL 加载 `screen` 技能作为本轮系统提示

#### Scenario: 按阶段加载 pre_interview
- **WHEN** `session.current_stage = "pre_interview"`
- **THEN** 系统 SHALL 加载 `pre_interview` 技能作为本轮系统提示

### Requirement: 每技能工具限定

Agent 工具循环本轮 SHALL 只暴露当前技能 `allowed-tools` 中列出的工具。各技能工具列表 SHALL 为：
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
