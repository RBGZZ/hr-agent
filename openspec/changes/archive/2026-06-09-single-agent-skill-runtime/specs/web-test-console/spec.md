# Web Test Console

## ADDED Requirements

### Requirement: 事件触发面板

控制台 SHALL 能向单 Agent 触发三类事件：候选人消息、面试完成（提交 InterviewRecord）、HR 决策（offer / reject）。

#### Scenario: 触发面试完成
- **WHEN** 在控制台对某候选人提交一份面试记录
- **THEN** SHALL 以 `event.type=interview_completed` 调用该会话的 run

### Requirement: 会话视图

控制台 SHALL 展示当前会话状态：`current_stage`、`pending`、记忆摘要 / 最近轮、已有评分。

#### Scenario: 查看会话
- **WHEN** 选中一个候选人
- **THEN** 控制台 SHALL 显示其会话的阶段、pending 标志与评分

### Requirement: 技能执行 Trace

控制台 SHALL 展示当前激活的技能名、该轮的工具调用序列与 `finish` 的 outcome。

#### Scenario: 一轮 Trace
- **WHEN** 处理 `screen` 阶段的一轮
- **THEN** Trace SHALL 显示 `skill=screen`、工具序列（如 get_candidate_resume、match_jd）与 outcome

### Requirement: HR 决策门

对处于终局阶段的候选人，控制台 SHALL 呈现评分 + 建议，并提供由人工点击的 offer / 拒信动作；该动作 SHALL 以 `hr_decision` 事件触发，SHALL NOT 自动发送。

#### Scenario: 终局人工决策
- **WHEN** 选中处于 offer_pending 的候选人
- **THEN** 控制台 SHALL 显示评分与建议，并仅在人工点击「发 offer」时以 `hr_decision` 事件触发发送
