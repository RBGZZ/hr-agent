# agent-tool-http-client Specification

## Purpose
Agent Client 通过 HTTP REST 调用 Server 的平台工具端点执行工具。Agent 不能直接读取候选人数据或直接联系候选人，所有取数、发消息和回写 trace 都必须经过平台 API。

## ADDED Requirements

### Requirement: 工具调用走 HTTP REST

Agent Client 在 LLM 决定调用工具时，SHALL 将调用转为 HTTP POST 请求发往 Server 的 `/api/tools/{tool_name}` 端点，而非本地进程内执行。请求体 SHALL 包含工具的所有参数（含 `candidate_id`）。

#### Scenario: 远程调用 get_candidate_resume
- **WHEN** LLM 决定调用 get_candidate_resume(candidate_id="resume_01")
- **THEN** Agent SHALL 发起 `POST http://server:8080/api/tools/get_candidate_resume` 请求体 `{"candidate_id": "resume_01"}`
- **AND** SHALL 等待 HTTP 响应后继续 LLM 循环

#### Scenario: 远程调用 match_jd
- **WHEN** LLM 决定调用 match_jd(jd_id="jd_03", resume_id="resume_01")
- **THEN** Agent SHALL 发起 `POST /api/tools/match_jd` 请求体 `{"jd_id": "jd_03", "resume_id": "resume_01"}`

#### Scenario: 回复候选人必须经过平台
- **WHEN** LLM 决定调用 send_message(candidate_id="resume_01", content="你好")
- **THEN** Agent SHALL 发起 `POST /api/tools/send_message` 请求体 `{"candidate_id": "resume_01", "content": "你好"}`
- **AND** SHALL NOT 直接向 WebUI WebSocket 发送候选人消息

#### Scenario: 回写 Agent trace
- **WHEN** Agent 完成一轮并生成 tool_calls、stage、outcome、scores
- **THEN** Agent SHALL 通过平台 API 或 `/ws/agent` turn_done 消息将 trace 回写 Server

### Requirement: 工具调用结果注入 LLM 循环

Agent SHALL 将 HTTP 响应中的 `data` 字段格式化为字符串，作为 tool role 消息注入 LLM 的 tool_use 循环，格式与当前 `run_skill` 中 `messages.append({"role": "tool", ...})` 一致。`result_summary` 和 `result_status` SHALL 记录到 tool_calls 追踪列表中。

#### Scenario: 成功响应注入
- **WHEN** Server 返回 `{"status": "ok", "data": {"parsed": {...}}, "summary": "获取到简历"}`
- **THEN** Agent SHALL 以 `data` 内容作为 tool 消息注入 LLM 循环
- **AND** Agent SHALL 将该候选人数据响应持久化备份到 `sessions/{cid}/backup/`

### Requirement: HTTP 错误处理

当 Server 不可达或工具调用失败（HTTP 4xx/5xx）时，Agent SHALL 将错误信息格式化为 tool error 消息注入 LLM 循环，允许 LLM 自行决策重试或产出 fail。

#### Scenario: Server 不可达
- **WHEN** Server HTTP 请求超时
- **THEN** Agent SHALL 向 LLM 注入 `"ERROR: Tool execution failed: Connection timeout"` 作为 tool 响应
- **AND** 不中断 LLM 循环
