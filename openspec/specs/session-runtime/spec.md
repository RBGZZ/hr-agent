# session-runtime Specification

## Purpose
Event-driven, per-candidate session runtime with serialized turn execution, cross-session parallelism, and an interface that allows swapping storage backends.

## Requirements
### Requirement: 事件驱动统一入口

系统 SHALL 提供 `run(candidate_id, event)` 作为唯一入口，`event.type ∈ {candidate_msg, interview_completed, hr_decision}`。系统 SHALL 按 `session.current_stage` 加载技能，并把该 event 喂入技能上下文。

#### Scenario: 面试完成事件
- **WHEN** 以 `event.type=interview_completed`（含 InterviewRecord）调用 run
- **THEN** 系统 SHALL 加载 interview 技能并进入其评分分支

#### Scenario: 候选人消息事件
- **WHEN** 以 `event.type=candidate_msg` 调用 run
- **THEN** 系统 SHALL 加载当前阶段技能处理该消息

### Requirement: 一候选人一会话

每个 `candidate_id` SHALL 对应唯一会话，`session_id = candidate_id`。同一候选人的所有事件 SHALL 落到同一会话。

#### Scenario: 同会话连续
- **WHEN** 同一 candidate_id 先后来 candidate_msg 与 interview_completed
- **THEN** 两者 SHALL 作用于同一会话状态与记忆

### Requirement: 会话隔离

不同候选人的会话状态与记忆 SHALL 互不可见、互不影响。

#### Scenario: 记忆不串
- **WHEN** 处理候选人 B 的事件
- **THEN** 候选人 A 的记忆/状态 SHALL NOT 出现在 B 的上下文中

### Requirement: 并发按会话串行

`SessionManager` SHALL 对同一会话的事件串行处理（整轮 load→run→save 持会话锁），SHALL 允许不同会话并行处理。

#### Scenario: 同会话不竞态
- **WHEN** 同一候选人的两个事件几乎同时到达
- **THEN** 二者 SHALL 串行处理，不发生状态竞态/丢更新

#### Scenario: 跨会话并行
- **WHEN** 不同候选人的事件同时到达
- **THEN** 它们 SHALL 并行处理，互不阻塞

### Requirement: 并发实现接口预留

`SessionManager` 与会话存储 SHALL 定义在接口之后，使单进程内存实现可被文件锁 / DB 实现替换，而不改动技能与 agent 循环代码。

#### Scenario: 实现可换
- **WHEN** 将进程内锁/内存存储替换为文件锁/DB 实现（满足同一接口）
- **THEN** 技能与 agent 循环代码 SHALL 无需修改
