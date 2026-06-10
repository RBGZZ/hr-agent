# pre-interview-stage Specification

## Purpose
面试前协调阶段，位于 screen 和 interview 之间，Agent 主动通知候选人通过筛选并协调面试时间。

## ADDED Requirements

### Requirement: 主动通知候选人通过筛选

进入 pre_interview 阶段后，Agent SHALL 立即调用 `send_message` 通知候选人已通过简历筛选，并建议一个默认面试时间。

#### Scenario: 进入阶段自动通知
- **WHEN** 阶段推进到 pre_interview
- **THEN** Agent SHALL 调用 `send_message` 告知候选人通过筛选
- **AND** 消息中 SHALL 包含建议的面试时间

### Requirement: 预定默认面试时间

Agent SHALL 调用 `schedule_interview` 预占一个默认面试时段（根据当前日期 +1 天生成），后续可根据候选人反馈调整。

#### Scenario: 预占时段
- **WHEN** 通知候选人后
- **THEN** Agent SHALL 调用 `schedule_interview` 预占一个时段
- **AND** 该时间 SHALL 由 LLM 基于当前上下文生成

### Requirement: 根据候选人反馈调整面试

候选人可接受、拒绝或要求更改面试时间。Agent SHALL 处理反馈并相应调整（重新调用 `schedule_interview` 修改时间），直至确认或放弃。

#### Scenario: 候选人接受
- **WHEN** 候选人回复确认面试时间
- **THEN** Agent SHALL `finish(advance)` 推进到 interview

#### Scenario: 候选人要求更改
- **WHEN** 候选人回复希望更改面试时间
- **THEN** Agent SHALL 调用 `schedule_interview` 重新安排
- **AND** `finish(stay)` 等待确认

#### Scenario: 候选人放弃或失联
- **WHEN** 候选人明确放弃或长时间无回复
- **THEN** Agent SHALL `finish(fail)` 推进到 decide

### Requirement: 技能工具限定

pre_interview 技能 SHALL 仅暴露 `send_message`、`schedule_interview`、`get_conversation_history` 三个工具。

#### Scenario: 工具白名单
- **WHEN** pre_interview 阶段被激活
- **THEN** LLM SHALL 只能调用上述三个工具
- **AND** 调用 `match_jd` 或 `get_interview_feedback` SHALL 被拒绝
