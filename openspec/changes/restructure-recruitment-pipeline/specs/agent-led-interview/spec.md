# agent-led-interview Specification

## Purpose
Agent 自主面试——进入 interview 阶段后 Agent 主动发起并完成面试，包括回顾简历、多轮问答、评分、通知结果。

## ADDED Requirements

### Requirement: Agent 主动发起面试

进入 interview 阶段后，Agent SHALL 主动调用 `send_message` 向候选人发起面试，而非等待候选人输入。

#### Scenario: 自动启动面试
- **WHEN** 阶段推进到 interview
- **THEN** Agent SHALL 调用 `send_message` 告知候选人面试即将开始并请求确认

### Requirement: 基于简历出题

Agent SHALL 在面试开始前调用 `get_candidate_resume` 回顾候选人简历，并 SHALL 基于简历内容生成针对性问题。

#### Scenario: 回顾简历生成问题
- **WHEN** 候选人确认开始面试
- **THEN** Agent SHALL 调用 `get_candidate_resume`
- **AND** 后续面试问题 SHALL 引用简历中的技能、项目或经验

### Requirement: 多轮问答

Agent SHALL 与候选人进行多轮问答，每轮由 Agent 提问、候选人回答。轮数由 LLM 自主判断（建议 3-5 轮），基于回答质量灵活调整。

#### Scenario: 完成多轮面试
- **WHEN** 面试进行中
- **THEN** Agent SHALL 至少进行 3 轮问答
- **AND** LLM SHALL 基于候选人回答质量判断是否继续或结束

### Requirement: 自主评分并保存

面试结束后，Agent SHALL 调用 `save_score` 保存综合评分（含分数、评价维度、优缺点），并 SHALL 调用 `send_message` 通知候选人结果。

#### Scenario: 评分保存与通知
- **WHEN** LLM 判断面试信息充分可结束
- **THEN** Agent SHALL 调用 `save_score(candidate_id, "interview", {score, evaluation, ...})`
- **AND** Agent SHALL 调用 `send_message` 向候选人告知面试结果

### Requirement: 面试结果推进

评分完成后，Agent SHALL 根据评分结果推进阶段：达标 `finish(pass)` 进入 decide，不达标 `finish(fail)` 进入 decide。

#### Scenario: 面试通过
- **WHEN** 评分 ≥ 60（及格线）
- **THEN** Agent SHALL `finish(pass)` 推进到 decide

#### Scenario: 面试不通过
- **WHEN** 评分 < 60
- **THEN** Agent SHALL `finish(fail)` 推进到 decide

### Requirement: 技能工具限定

interview 技能 SHALL 仅暴露 `send_message`、`get_candidate_resume`、`save_score` 三个工具。

#### Scenario: 工具白名单
- **WHEN** interview 阶段被激活
- **THEN** LLM SHALL 只能调用上述三个工具
- **AND** 调用 `schedule_interview` 或 `get_interview_feedback` SHALL 被拒绝
