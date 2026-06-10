# stage-machine Delta Specification

## REMOVED Requirements

### Requirement: 迁移护栏校验

**Reason**: communicate 和 screen 合并后，简历检查由 screen 技能内部通过 `get_candidate_resume` 工具完成，不再需要阶段机层面的 guard 函数。

**Migration**: 删除 `guard()` 函数及其调用点（`src/pipeline/stage_machine.py:31-34`、`src/runtime/agent.py:50`）。screen 技能通过 get_candidate_resume 工具自行判断简历是否存在。

## MODIFIED Requirements

### Requirement: 四个宏阶段

阶段集合 SHALL 为 `screen`、`pre_interview`、`interview`、`decide`。`eliminated` SHALL 是 `decide` 阶段的产出而非独立阶段；`pre_interview` SHALL 位于 screen 和 interview 之间，负责面试时间协调。默认阶段 SHALL 为 `screen`。

#### Scenario: 阶段集合
- **WHEN** 检视阶段定义
- **THEN** 宏阶段 SHALL 恰为 screen / pre_interview / interview / decide

### Requirement: 结构化 finish 迁移

每轮技能 SHALL 产出 `finish(outcome)`，`outcome ∈ {stay, advance, pass, fail}`。仅当 `outcome ≠ stay` 时 SHALL 触发阶段迁移；`stay` SHALL 保持当前阶段。迁移规则 SHALL 为：
- screen(pass) → pre_interview
- pre_interview(advance) → interview
- interview(pass) → decide
- 任意阶段(fail) → decide

#### Scenario: 留在原阶段
- **WHEN** 技能产出 `finish(stay)`
- **THEN** `session.current_stage` SHALL 不变，下条事件仍载入同一技能

#### Scenario: screen 通过进入面试协调
- **WHEN** screen 技能产出 `finish(pass)`
- **THEN** 系统 SHALL 将阶段更新为 `pre_interview`

#### Scenario: 任意阶段失败进入终局
- **WHEN** 任意阶段技能产出 `finish(fail)`
- **THEN** 系统 SHALL 将阶段更新为 `decide`
