# Tool Registry

## ADDED Requirements

### Requirement: 统一工具注册

系统 SHALL 提供 ToolRegistry 作为所有工具的单一注册源。工具通过 `@tool` 装饰器声明并自动注册。Registry SHALL 提供 `get(name)`, `list_all()`, `list_by_tag(tag)`, `execute(name, **params)`, `batch_execute([ToolCall])` 方法。

#### Scenario: 装饰器自动注册
- **WHEN** 定义 `@tool(name="get_candidate_state", tags=["candidate","read"])` 的函数
- **THEN** ToolRegistry.list_all() SHALL 包含该工具
- **AND** ToolRegistry.get("get_candidate_state") SHALL 返回 Tool 实例

#### Scenario: 批量执行
- **WHEN** 调用 batch_execute([ToolCall("get_candidate_resume", {cid}), ToolCall("match_jd", {cid, jd_id})])
- **THEN** 返回 [ToolResult(ok), ToolResult(ok)]，每个含 data + summary + duration_ms

### Requirement: ToolResult 标准化

所有工具 SHALL 返回 ToolResult 对象。ToolResult 包含 status ("ok"|"error"), data (dict), summary (str), duration_ms (int)。

#### Scenario: 成功调用
- **WHEN** 工具执行成功
- **THEN** 返回 ToolResult(status="ok", data={...}, summary="skills=5 exp=2", duration_ms=12)

#### Scenario: 错误调用
- **WHEN** 工具执行失败
- **THEN** 返回 ToolResult(status="error", data={}, summary="error message", duration_ms=0)

### Requirement: CandidateStore 题库驱动

系统 SHALL 提供 CandidateStore 作为开发阶段数据源。从 `tests/test_data/fixtures/` 加载 16 份简历和 16 份 JD。SHALL 支持 `get_candidate(cid)`, `get_resume(cid)`, `has_resume(cid)`, `get_jd(jd_id)`, `send_message(cid, content)`, `get_conversation(cid)` 方法。

#### Scenario: 发送消息自动回复
- **WHEN** CandidateStore.send_message("c001", "请发一份简历")
- **THEN** 对话历史 SHALL 追加 HR 消息
- **AND** SHALL 自动生成候选人回复 (含简历内容摘要)
- **AND** 延迟 0.5-2s 模拟真实响应

### Requirement: MCP Server 自动生成

MCP Server SHALL 通过 ToolRegistry 自动生成工具列表，而非手动维护 TOOL_HANDLERS dict。`create_mcp_server()` SHALL 遍历 ToolRegistry.list_all() 生成 Tool Schema。

#### Scenario: MCP 工具列表自动同步
- **WHEN** 新增一个 @tool 装饰的工具
- **THEN** MCP Server list_tools() SHALL 自动包含新工具

### Requirement: Web 工具调用事件

工具调用过程中 SHALL 通过 WebSocket 推送 `tool_call_start` 和 `tool_call_done` 事件。tool_call_done SHALL 包含 params、result (status + data + summary + duration_ms)。

#### Scenario: 工具调用事件推送
- **WHEN** ToolRegistry 执行一个工具
- **THEN** SHALL emit tool_call_start (tool_name, params)
- **AND** SHALL emit tool_call_done (tool_name, params, result, duration_ms)
