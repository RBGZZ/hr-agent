# layered-memory Specification

## Purpose
三层持久化记忆系统：L1 会话状态 (state.json)、L2 候选人档案 (profile.json)、L3 对话流水 (memory.jsonl)。

## ADDED Requirements

### Requirement: 三层文件结构

每个候选人 SHALL 在 `sessions/<cid>/` 下拥有三个持久化文件：`state.json`（会话状态）、`profile.json`（候选人档案）、`memory.jsonl`（对话流水）。文件不存在 SHALL 自动创建。

#### Scenario: 目录结构
- **WHEN** 新候选人首次创建会话
- **THEN** SHALL 创建 state.json（默认值）、profile.json（空对象）、memory.jsonl（空文件）

### Requirement: 会话启动加载

会话启动时 SHALL 依次加载 state.json → profile.json → memory.jsonl。memory.jsonl 的内容 SHALL 全量加载到 `SessionState.conversation` 列表中。

#### Scenario: 首次启动
- **WHEN** 候选人无历史会话文件
- **THEN** SessionState.conversation SHALL 为空列表
- **AND** SessionState.profile SHALL 为空字典

#### Scenario: 有历史会话
- **WHEN** 候选人已有 memory.jsonl 内容
- **THEN** SessionState.conversation SHALL 包含所有历史对话记录

### Requirement: 对话追加写入

每轮 turn 完成后，handler SHALL 将本轮产生的候选人消息和 Agent 消息追加写入 `state.conversation` 和 `memory.jsonl`。每条记录 SHALL 包含 role、content、stage、ts 字段。

#### Scenario: 写入候选人和 Agent 消息
- **WHEN** 一轮 turn 完成，候选人发送了"你好"，Agent 发送了"你好张三，请发简历"
- **THEN** memory.jsonl SHALL 追加两条记录
- **AND** 每条 SHALL 含 role（candidate/hr）、content、stage（screen）、ts（ISO 时间戳）

#### Scenario: Agent 未发消息
- **WHEN** 一轮 turn 完成，Agent 调用了工具但未调 send_message
- **THEN** memory.jsonl SHALL 至少追加候选人的消息记录

### Requirement: 按阶段标注

每条对话记录 SHALL 标注 `stage` 字段，值为写入时 `session.current_stage`。Agent 加载上下文时可 SHALL 快速识别各段对话所属的招聘阶段。

#### Scenario: 跨阶段对话
- **WHEN** 候选人在 screen 和 interview 阶段都有对话
- **THEN** memory.jsonl 中各条记录的 stage 字段 SHALL 分别标注为 screen 和 interview
