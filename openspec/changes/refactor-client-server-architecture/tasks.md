## 1. Server 轻量化：HTTP 工具端点

- [ ] 1.1 在 server.py 新增 `POST /api/tools/{tool_name}` 端点，从请求体解析工具参数，调用 ToolRegistry 执行并返回 `{"status":"ok"|"error","data":...,"summary":...}`
- [ ] 1.2 移除 server.py 中的 Agent/SessionManager/LLMProvider 初始化和直接调用逻辑
- [ ] 1.3 保留 CandidateStore 在 Server 侧的初始化和工具可用性
- [ ] 1.4 扩展平台 API 语义：候选人资料、简历、JD、会话历史、面试记录、Agent trace/stage 快照都只能由 Server 提供或保存
- [ ] 1.5 `send_message` 工具执行时写入平台会话历史，并通过 `/ws/chat/{cid}` 转发给候选人 WebUI

## 2. Server 轻量化：WS 消息中继

- [ ] 2.1 新增 `/ws/agent` 端点，维护 Agent 连接引用，支持向 Agent 推送 webhook 事件（candidate_msg、resume_available、hr_decision、interview_submitted）
- [ ] 2.2 重构 `/ws/chat/{cid}` 端点，移除 Agent.turn() 直接调用，改为将消息中继到 Server 内部路由
- [ ] 2.3 实现 cid 路由映射：WebUI 消息按 cid 推送到 Agent WS，Agent 的 turn_done/turn_start/turn_error 按 cid 转发到对应 WebUI 连接
- [ ] 2.4 新增 `simulate_interview` 消息处理：接收 WebUI 的模拟面试请求 → 调用 generate_mock_interview → 推送 interview_submitted 事件到 Agent
- [ ] 2.5 新增 `hr_decision` 消息处理：接收 WebUI 的决策 → 推送 hr_decision 事件到 Agent
- [ ] 2.6 新增 `send_resume` 消息处理：接收 WebUI 发送简历信号 → Server 记录平台侧简历提交 → 推送 resume_available 事件到 Agent，禁止伪造候选人简历文本
- [ ] 2.7 保存 Agent turn trace：接收 turn_done 后按 cid 持久化 tool_calls、stage、outcome、scores、pending 快照

## 3. Agent Client：独立进程入口

- [ ] 3.1 新建 `src/agent_client/__init__.py` 和 `src/agent_client/main.py`，Agent 作为独立 asyncio 进程启动，连接 Server WS
- [ ] 3.2 实现 WS 消息接收循环：解析 Server 推送的事件（candidate_msg、resume_available、hr_decision、interview_submitted），按 cid 路由到 SessionManager.run()
- [ ] 3.3 移植 SessionManager/SessionStore 到 Agent Client，保持 per-cid asyncio.Lock 串行化
- [ ] 3.4 实现懒加载：首条平台事件到达时 SessionStore.load_state(cid)，无记忆则创建新会话
- [ ] 3.5 保持 Agent.turn() 核心逻辑不变（SkillRegistry → run_skill → advance_stage）
- [ ] 3.6 确保 Agent 不初始化、不导入 CandidateStore；候选人事实数据必须通过平台工具 API 获取
- [ ] 3.7 支持 resume_available 事件进入技能上下文，由 Agent 自主决定是否调用 get_candidate_resume

## 4. Agent Client：工具 HTTP 调用层

- [ ] 4.1 新建 `src/agent_client/tool_http.py`，实现 HTTP 工具执行器：将 tool_name + arguments 转为 `POST /api/tools/{tool_name}` 请求
- [ ] 4.2 替换 run_skill 中的 `registry.execute()` 为 HTTP 调用，保持 `tool_calls` 追踪和 result_summary/result_status 记录
- [ ] 4.3 HTTP 错误处理：超时/4xx/5xx 注入 tool error 消息到 LLM 循环，不断循环
- [ ] 4.4 Agent 回复候选人必须通过 `send_message` 平台工具，不允许直接写 WebUI WebSocket

## 5. Agent Client：持久化本地备份

- [ ] 5.1 在工具 HTTP 调用层新增备份逻辑：候选人数据类工具成功后写入 `sessions/{cid}/backup/{tool_mapped_name}.json`（含 backed_up_at 时间戳）
- [ ] 5.2 使用临时文件 + 原子替换持久化备份，确保 Agent 重启后备份仍可读
- [ ] 5.3 备份对 LLM/Skill 透明——备份逻辑在工具执行层完成，不修改 SKILL.md 或 agent_loop
- [ ] 5.4 平台 API 正常可用时优先调用平台获取最新数据；本地备份不反向覆盖平台
- [ ] 5.5 按 cid 隔离备份目录，覆盖候选人资料、简历、会话历史、JD、面试记录、匹配结果

## 6. WebUI 前端改造

- [ ] 6.1 移除 WebUI 对 `POST /api/candidates/{cid}/interview-complete` 和 `POST /api/candidates/{cid}/decision` HTTP 端点的依赖
- [ ] 6.2 聊天消息改为通过 WS 发送 `{"type":"hr_input"}`，接收 `turn_done` 更新界面
- [ ] 6.3 Trace 面板展示完整工具调用链：每个工具的 name、arguments、result_summary、result_status、duration_ms
- [ ] 6.4 新增"模拟面试"按钮：pre_interview 阶段显示，点击发送 `{"type":"simulate_interview","cid":"..."}`
- [ ] 6.5 HR 决策按钮改为发送 WS `{"type":"hr_decision","decision":"offer"|"reject"}`
- [ ] 6.6 修改"发送简历"按钮：只发送 `{"type":"send_resume","cid":"..."}` 平台信号，不拼接或发送简历自然语言文本
- [ ] 6.7 修复前端中文乱码，保证 HTML、WebSocket JSON、日志展示均使用 UTF-8

## 7. CLI 改造为测试入口

- [ ] 7.1 重构 `src/cli.py`：连接 Server WS，发送 candidate_msg/send_resume/simulate_interview 事件，接收 turn_done 并断言 stage/outcome/scores
- [ ] 7.2 支持 `--test-scenario` 参数：指定测试场景（如 screen_pass、screen_fail、interview_flow）
- [ ] 7.3 输出测试结果（pass/fail）和 Agent 响应详情

## 8. 测试验证

- [ ] 8.1 更新现有 101 个快速测试，适配新架构（Mock provider 不变）
- [ ] 8.2 新增 Server 端点测试：验证 HTTP 工具端点返回正确数据
- [ ] 8.3 新增 WS 中继测试：验证消息按 cid 正确路由
- [ ] 8.4 新增 Agent 持久化备份测试：验证 backup 写入、UTF-8 JSON、重启后可读、按 cid 隔离
- [ ] 8.5 端到端测试：模拟完整候选人流程（打招呼 → 投简历 → 筛选 → 模拟面试 → HR 决策）
- [ ] 8.6 运行 `pytest -m "not slow and not requires_api_key"` 确认全部通过
