# stage-machine Specification

## Purpose
4-macro-stage recruitment pipeline with structured skill outcomes, guardrail validation, and a human gate that grants send tools only on explicit HR authorization.

## Requirements
### Requirement: 四个宏阶段

阶段集合 SHALL 为 `communicate`、`screen`、`interview`、`decide`。`eliminated` SHALL 是 `decide` 阶段的产出而非独立阶段；技术面与 HR 面 SHALL 由同一 `interview` 阶段以 `round` 字段区分。

#### Scenario: 阶段集合
- **WHEN** 检视阶段定义
- **THEN** 宏阶段 SHALL 恰为 communicate / screen / interview / decide

### Requirement: 结构化 finish 迁移

每轮技能 SHALL 产出 `finish(outcome)`，`outcome ∈ {stay, advance, pass, fail}`。仅当 `outcome ≠ stay` 时 SHALL 触发 `pipeline.next_stage` 迁移；`stay` SHALL 保持当前阶段。

#### Scenario: 留在原阶段
- **WHEN** 技能产出 `finish(stay)`
- **THEN** `session.current_stage` SHALL 不变，下条事件仍载入同一技能

#### Scenario: 触发迁移
- **WHEN** 技能产出 `finish(pass)`
- **THEN** 系统 SHALL 经 `pipeline.next_stage` 计算并（经护栏后）更新阶段

### Requirement: 迁移护栏校验

在写入新阶段前，系统 SHALL 对照 store 现实校验迁移合法性；不合法 SHALL 驳回并保持当前阶段。

#### Scenario: 无简历不得进筛选
- **WHEN** `communicate` 技能产出 `advance` 但 store 中该候选人无简历
- **THEN** 系统 SHALL 驳回迁移并保持 `communicate`

### Requirement: 人工闸（事件授予发送工具）

任何技能的 `allowed-tools` 默认 SHALL NOT 含 `send_offer` / `send_rejection`。仅当 `event.type = hr_decision` 时，loader SHALL 在该轮临时授予对应发送工具。

#### Scenario: 平时发不出
- **WHEN** `decide` 阶段处理非 hr_decision 事件
- **THEN** 本轮 SHALL 无 `send_offer`/`send_rejection` 工具，Agent 物理无法发送

#### Scenario: 人工授权后可发
- **WHEN** 收到 `event.type=hr_decision`（offer）
- **THEN** loader SHALL 在该轮授予 `send_offer`，技能据此发送 offer
