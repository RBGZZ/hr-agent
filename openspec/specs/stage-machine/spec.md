# stage-machine Specification

## Purpose
4-macro-stage recruitment pipeline with structured skill outcomes and a human gate that grants send tools only on explicit HR authorization.

## Requirements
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

### Requirement: 人工闸（事件授予发送工具）

任何技能的 `allowed-tools` 默认 SHALL NOT 含 `send_offer` / `send_rejection`。仅当 `event.type = hr_decision` 时，loader SHALL 在该轮临时授予对应发送工具。

#### Scenario: 平时发不出
- **WHEN** `decide` 阶段处理非 hr_decision 事件
- **THEN** 本轮 SHALL 无 `send_offer`/`send_rejection` 工具，Agent 物理无法发送

#### Scenario: 人工授权后可发
- **WHEN** 收到 `event.type=hr_decision`（offer）
- **THEN** loader SHALL 在该轮授予 `send_offer`，技能据此发送 offer
