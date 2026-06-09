# pipeline-rules Specification

## Purpose
TBD - created by archiving change split-conversation-and-scoring-agents. Update Purpose after archive.
## Requirements
### Requirement: 阶段迁移纯函数

系统 SHALL 提供一个纯函数 `next_stage(current_stage, verdict)` 来集中表达面试结果到下一阶段的映射，供任何写回 store 的一方调用，避免迁移逻辑散落在多张图中。映射 SHALL 满足：`tech_interview + pass → hr_interview`；`hr_interview + pass → offer_pending`；`(tech_interview | hr_interview) + fail → eliminated`（人工闸由行为保证，见下一需求，不自动发拒信）。

#### Scenario: 技术面通过
- **WHEN** 调用 next_stage(tech_interview, pass)
- **THEN** SHALL 返回 hr_interview

#### Scenario: HR 面通过进入待 offer
- **WHEN** 调用 next_stage(hr_interview, pass)
- **THEN** SHALL 返回 offer_pending

#### Scenario: 面试失败进入 eliminated
- **WHEN** 调用 next_stage(tech_interview, fail) 或 next_stage(hr_interview, fail)
- **THEN** SHALL 返回 eliminated

### Requirement: 终局动作人工决策闸

发放 offer 与发送拒信 SHALL NOT 由任何 Agent 自动执行。到达终局阶段时，系统 SHALL 仅产出建议并呈现给 HR，实际的 offer / 拒信发送 SHALL 由人工动作触发。

#### Scenario: 待发 offer 需人工
- **WHEN** 候选人到达 offer_pending
- **THEN** 系统 SHALL 呈现 offer 建议给 HR
- **AND** SHALL NOT 自动向候选人发送 offer

#### Scenario: 淘汰拒信需人工
- **WHEN** 候选人到达 eliminated（面试失败）
- **THEN** 系统 SHALL 呈现淘汰建议给 HR
- **AND** SHALL NOT 自动向候选人发送拒信

### Requirement: 中间推进可自动

非终局的阶段推进（tech 面通过进入 hr 面）SHALL 允许自动发生，不需人工决策闸。

#### Scenario: 中间推进无需人工
- **WHEN** 调用 next_stage(tech_interview, pass) 得到 hr_interview
- **THEN** 系统 MAY 自动据此推进并发起下一轮，无需人工确认

