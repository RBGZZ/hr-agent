## ADDED Requirements

### Requirement: HR 能通过 Agent 向候选人发送消息
系统 SHALL 提供 `send_message` 工具接口，HR 指定候选人 ID 和消息内容后，Agent 调用该工具完成消息发送。

#### Scenario: 发送文本消息
- **WHEN** HR 指令 "帮我在沟通中回复张三，就说收到简历了，会尽快评估"
- **THEN** 系统调用 `send_message(candidate_id="zhangsan", content="收到简历了，会尽快评估")`，返回 `{message_id, status: "sent"}`

#### Scenario: 发送主动打招呼消息
- **WHEN** HR 指令 "帮我主动跟候选人李四打个招呼"
- **THEN** 系统调用 `send_greeting(candidate_id="lisi")`，使用默认打招呼模板发送消息

### Requirement: Agent 能获取候选人的对话历史
系统 SHALL 提供 `get_conversation_history` 工具接口，返回指定候选人的最近 N 条对话记录。

#### Scenario: 加载对话上下文
- **WHEN** HR 点击进入张三的对话窗口
- **THEN** 系统调用 `get_conversation_history(candidate_id="zhangsan", limit=20)`，返回最近 20 条消息的 `[{role, content, timestamp}]` 列表

### Requirement: 系统支持多候选人并发会话管理
系统 SHALL 使用 LangGraph 的 `thread_id` 机制隔离不同候选人的会话状态，确保并发操作不互相干扰。

#### Scenario: 同时处理两个候选人
- **WHEN** HR 在候选人张三的界面中请求评分，同时在候选人李四的界面中请求发消息
- **THEN** 两个操作使用不同的 `thread_id`，各自的 `AgentState` 互不干扰
