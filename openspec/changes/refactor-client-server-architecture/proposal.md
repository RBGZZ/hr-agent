## Why

当前系统将 Agent 运行时、LLM 调用、Session 管理、题库数据和 Web 服务全耦合在一个 FastAPI 进程中。这导致三个问题：(1) 架构不可拆——Agent 与 Server 无法独立部署/扩展/测试；(2) 不符合真实招聘平台交互模式——候选人与 Agent 不应直连，Agent 只能通过平台获取候选人数据和发送消息；(3) 前端展示信息不足——WebUI 缺少模拟面试入口和完整的 Agent 工具调用链 Trace。

本次重构将系统解耦为三层独立进程：平台 Server（候选人数据与消息的权威事实源）、Agent Client（推理+会话运行时+持久化本地备份）、WebUI Client（候选人视角测试控制台），通过 WebSocket（平台事件推送）+ HTTP REST（平台 API 调用）通信，模拟“候选人-平台-Agent”的真实招聘平台交互模式。

## What Changes

- **BREAKING:** Server 不再内嵌 Agent 运行时——拆出独立 Agent Client 进程
- **BREAKING:** 工具调用从进程内执行改为 HTTP REST 调用 Server 端点
- **BREAKING:** Session 状态从 Server 迁移到 Agent Client 本地管理
- **BREAKING:** WebUI 从 Server 内嵌改为独立 WS 客户端连接
- **BREAKING:** CLI 从 HR 交互模式改为自动化测试入口
- 新增：平台事件推送通道（Server → Agent WS）
- 新增：工具 HTTP 端点（Server 题库暴露为 REST API）
- 新增：Agent 持久化本地备份（sessions/{cid}/backup/）
- 新增：WebUI 模拟面试按钮、完整工具调用链 Trace 展示
- 保留：SKILL.md 技能系统、4 阶段管道、人工闸机制、双 persona 语义（候选人气泡靠左 / HR 气泡靠右）

## Capabilities

### New Capabilities

- **platform-message-relay**: Server 作为平台模拟器，通过两条 WS 端点（/ws/agent 推事件、/ws/chat/{cid} 候选人通道）按 candidate_id 路由消息；候选人与 Agent 只能通过平台交流。
- **agent-tool-http-client**: Agent Client 的工具调用通过 HTTP POST /api/tools/* 向 Server 发起；Agent 只能通过平台 API 获取候选人资料、简历、JD、会话历史和面试记录。
- **agent-persistent-backup**: Agent Client 从 Server 拉取候选人数据后，必须在 sessions/{cid}/backup/ 下持久化本地备份，支持审计、恢复、调试和复盘。

### Modified Capabilities

- **web-test-console**: WebUI 从内嵌页面改为独立 WS 客户端，扮演候选人视角；Trace 面板展示完整工具调用链（名称、参数、返回值、耗时）；新增"发送简历"和"模拟面试"平台信号按钮；人工闸 Offer/Reject 按钮保持不变。
- **candidate-store**: 题库从 Agent Client 移除，仅保留在 Server 侧作为平台权威数据源。工具调用的数据查询全部通过 HTTP REST 落到 Server。
- **session-runtime**: Session 状态完全由 Agent Client 本地管理（SessionStore 文件持久化），Server 不再持有任何 session。Agent 收到首条 candidate_msg 时懒加载已有 session，无记忆则创建新会话。

## Impact

- **src/web/server.py**: 大幅精简——移除 Agent 直接调用、SessionManager、LLM 初始化；新增 WS 中继逻辑、HTTP 工具端点
- **src/runtime/**: Agent 核心逻辑拆出到独立进程入口；新增 WS 客户端连接逻辑
- **src/tools/**: 工具执行改为 HTTP 调用远程 Server 端点；工具注册/ schema 不变
- **src/cli.py**: 改为自动化测试脚本入口
- **src/web/static/index.html**: 改为独立 WS 客户端、新增模拟面试按钮和 Trace 详情
- **通信协议**: 新增消息格式规范（turn_start、turn_done、turn_error、platform webhook events、tool API request/response）
