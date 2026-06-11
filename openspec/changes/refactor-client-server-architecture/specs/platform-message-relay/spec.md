# platform-message-relay Specification

## Purpose
轻量化 Server 作为招聘平台模拟器，提供候选人数据事实源、消息中继、题库查询、Agent trace 存储和静态文件托管，不持有 Agent 推理逻辑。

## ADDED Requirements

### Requirement: WebSocket 事件推送

Server SHALL 通过 `/ws/agent` 端点向 Agent Client 推送平台事件：
- `candidate_msg`: 候选人发出新消息
- `resume_available`: 候选人已向平台提交简历，Agent 可通过平台 API 拉取
- `hr_decision`: HR 做出终局决策（offer/reject）
- `interview_submitted`: 面试记录已提交

每条事件 SHALL 包含 `type`（事件类型）、`cid`（候选人 ID）、`payload`（事件数据）。

#### Scenario: 推送候选人消息事件
- **WHEN** 候选人在 WebUI 发送消息
- **THEN** Server SHALL 通过 /ws/agent 推送 `{"type": "candidate_msg", "cid": "...", "payload": {"text": "..."}}`

#### Scenario: 推送简历可用事件
- **WHEN** 候选人在 WebUI 点击"发送简历"
- **THEN** Server SHALL 记录平台侧简历提交动作
- **AND** Server SHALL 通过 /ws/agent 推送 `{"type": "resume_available", "cid": "...", "payload": {"resume_id": "...", "source": "platform"}}`

#### Scenario: 推送 HR 决策事件
- **WHEN** HR 在 WebUI 点击发 offer/拒信按钮
- **THEN** Server SHALL 推送 `{"type": "hr_decision", "cid": "...", "payload": {"decision": "offer"|"reject"}}`

### Requirement: WebSocket 聊天中继

Server SHALL 通过 `/ws/chat/{cid}` 端点为 WebUI Client 提供双向聊天通道：
- 接收 WebUI 的候选人消息和候选人动作（hr_input、send_resume、simulate_interview、hr_decision），转为平台事件推送给 Agent
- 接收 Agent 的 turn lifecycle 事件（turn_start、turn_done、turn_error），转发给对应 cid 的 WebUI 连接

#### Scenario: 转发候选人消息
- **WHEN** WebUI 发送 `{"type": "hr_input", "content": "你好"}`
- **THEN** Server SHALL 提取 cid，向 Agent /ws/agent 推送 candidate_msg 事件

#### Scenario: 发送简历不伪造候选人文本
- **WHEN** WebUI 发送 `{"type": "send_resume"}`
- **THEN** Server SHALL NOT 构造候选人自然语言简历文本
- **AND** Server SHALL 推送 resume_available 平台事件给 Agent

#### Scenario: 转发 turn_done
- **WHEN** Agent 发送 turn_done 到 Server
- **THEN** Server SHALL 按 result 中的 cid 转发给对应的 WebUI 连接

### Requirement: 工具 HTTP 端点

Server SHALL 暴露 `POST /api/tools/{tool_name}` 端点，接收 Agent 的工具调用请求，执行对应工具逻辑并返回结果。

端点的请求体 SHALL 为 JSON，包含工具参数；响应体 SHALL 为 `{"status": "ok"|"error", "data": {...}, "summary": "..."}`。

#### Scenario: 工具调用成功
- **WHEN** Agent POST `/api/tools/get_candidate_resume` 传入 `{"candidate_id": "resume_01"}`
- **THEN** Server SHALL 返回 `{"status": "ok", "data": {...}, "summary": "..."}`

#### Scenario: 工具调用失败
- **WHEN** Agent POST 到不存在的工具名
- **THEN** Server SHALL 返回 `{"status": "error", "data": {"error": "Tool not found: ..."}}`

### Requirement: 平台为候选人数据权威来源

Server SHALL 作为候选人资料、简历、JD、会话历史、面试记录、Agent trace 和阶段展示数据的权威来源。Agent SHALL NOT 直接读取 CandidateStore 或 WebUI 数据结构获取候选人事实数据。

#### Scenario: Agent 通过平台获取简历
- **WHEN** Agent 收到 resume_available 事件并需要读取简历
- **THEN** Agent SHALL 调用平台工具 API `get_candidate_resume`
- **AND** Server SHALL 从平台数据源返回简历数据

#### Scenario: Agent 通过平台发送候选人消息
- **WHEN** Agent 需要回复候选人
- **THEN** Agent SHALL 调用平台工具 API `send_message`
- **AND** Server SHALL 将该消息记录到平台会话历史并转发给对应 WebUI

### Requirement: 平台存储 Agent 工作痕迹

Server SHALL 接收并保存 Agent 每轮工作的 trace 数据，包括 turn_start、tool_calls、stage、outcome、scores、pending 和 Agent 发出的候选人消息。Trace SHALL 以 cid 隔离。

#### Scenario: 保存 turn trace
- **WHEN** Agent 完成一轮并发送 turn_done
- **THEN** Server SHALL 按 cid 保存该 turn 的 trace 数据
- **AND** Server SHALL 将 turn_done 转发给对应 WebUI

### Requirement: 按 candidate_id 路由

Server SHALL 维护 `/ws/chat/{cid}` 连接与 `/ws/agent` 连接之间的 cid 映射。消息路由 SHALL 以 `cid` 为键，将 Agent 的响应仅发送给对应候选人的 WebUI 连接。

#### Scenario: 消息隔离
- **WHEN** Agent 返回 resume_01 的 turn_done
- **THEN** 该结果 SHALL 仅转发给 resume_01 的 WebUI 连接，不发送给其他候选人的连接

### Requirement: 静态文件托管

Server SHALL 通过 HTTP GET 提供 WebUI 静态文件（HTML/JS/CSS），不依赖外部 CDN。静态文件 SHALL 位于 `src/web/static/` 目录。

#### Scenario: 访问 WebUI
- **WHEN** 浏览器请求 `GET /`
- **THEN** Server SHALL 返回 WebUI 的 index.html 页面
