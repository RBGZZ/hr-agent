## Context

BOSS直聘是当前国内主流招聘平台，HR每日需在平台上处理大量重复性操作：回复候选人消息、筛选简历、安排面试、跟踪流程进度。这些操作场景模式固定但缺乏智能化支持——HR需要手动判断每个候选人的招聘阶段并采取对应操作，效率低下且容易遗漏。

本项目构建一个基于 LangGraph + MCP + LLM 的招聘人事 Agent，自动感知场景、精准调用工具、生成智能回复。当前阶段所有 BOSS 直聘 API 调用使用 Mock 实现，接口签名预留真实对接路径。主 LLM 使用 DeepSeek，通过 Provider 接口支持未来切换。

## Goals / Non-Goals

**Goals:**
- 基于 LangGraph 构建可扩展的状态机编排引擎，支撑完整的招聘工作流
- 通过 MCP Server 暴露标准化的工具接口（Mock 实现），实现工具调用与业务逻辑的解耦
- 建立 LLM Provider 抽象层，当前接入 DeepSeek，未来可平滑切换
- 实现"招聘阶段 × 场景意图"的二维路由矩阵，自动决策工具调用和回复策略
- 支持在多环节（简历筛选、面试反馈）对候选人进行 LLM 语义评分
- 路由配置和回复模板外部化（YAML），独立于代码，便于业务调整

**Non-Goals:**
- 不自动发送 Offer（仅做状态标记）
- 不涉及职位发布/管理功能
- 当前阶段不对接 BOSS 直聘真实 API（全 Mock）
- 不做前端 UI（接入层预留，当前以 CLI 为主）
- 不做候选人端的对话界面（Agent 面向 HR 操作者）

## Decisions

### D1: 编排引擎 — LangGraph

**选择**: LangGraph StateGraph

**替代方案**:
- Claude Code Skill 编排（绑定 Claude 生态，不支持 DeepSeek 为主 LLM）
- 自定义 Python 状态机（重复造轮子，缺乏可视化调试）

**理由**: LangGraph 的状态图模型天然匹配招聘流程的阶段式推进；内置条件路由、状态持久化、可视图调试；与 LLM Provider 解耦，不绑定特定模型厂商。

### D2: 工具层 — MCP Server

**选择**: Python MCP SDK 实现工具服务器

**替代方案**:
- 直接在 LangGraph Node 中硬编码工具调用（耦合度高，切换真实 API 成本大）
- 使用 LangChain Tools（引入额外依赖，不如 MCP 标准化）

**理由**: MCP 是 Anthropic 推出的开放标准，工具接口定义清晰；Mock 与真实实现只需替换 Server 内部逻辑，Node 层无感知；未来可被任何 MCP 客户端复用。

### D3: LLM 接入 — Provider 抽象 + 工厂模式

**选择**: 定义 `ILLMProvider` 接口，DeepSeek 为首个实现，工厂模式管理多 Provider

**替代方案**:
- 直接使用 openai-compatible SDK 硬编码 DeepSeek endpoint（切换需改多处代码）
- 使用 LangChain LLM 抽象（过于通用，引入不必要的复杂度）

**理由**: 接口最小化（chat / scoreCandidate / matchJD / summarizeConversation 四个方法），语义清晰；工厂模式注册 + 配置驱动切换，未来加新 Provider 只需实现接口并注册。

### D4: 场景路由 — 集中式路由矩阵 + LLM 语义识别

**选择**: 第一阶段由 LLM 做场景识别，路由矩阵（YAML 配置）做工具映射

**替代方案**:
- 纯规则引擎（正则 + 关键词匹配做场景识别）— 准确率低，无法理解上下文
- 每个阶段独立子 Agent — 上下文传递复杂，调度开销大

**理由**: 场景识别是 LLM 强项（理解对话语义 + 招聘阶段上下文）；路由矩阵外部化，业务人员可以调整"什么场景调什么工具"而不需要改代码；低置信度标记 + HR 确认兜底，避免误判。

### D5: 评分机制 — LLM 语义评分

**选择**: 当前阶段纯 LLM 语义评分

**替代方案**:
- 规则驱动评分（硬性条件打分）— 可解释性强但灵活性差
- 规则初筛 + LLM 深度评分 — 成本更优但开发周期长

**理由**: 作为 V1 起点，纯 LLM 语义评分最灵活，后续可叠加规则层做粗筛。LLM 评分结果包含结构化字段（score / reasons / highlights / concerns），既可量化比较也可追溯理由。

### D6: 项目结构 — 三层分离

**选择**: `src/graph/` (编排) + `src/mcp_server/` (工具) + `src/llm/` (LLM) + `src/config/` (配置)

**理由**: 三层职责清晰，互不干扰；MCP 层和 LLM 层可独立测试；配置外部化后，路由和模板的调整不涉及代码变更。

## Risks / Trade-offs

- **[R1] LLM 场景识别准确率**: 中文招聘对话的语义理解可能存在偏差，尤其在边界场景（如候选人闲聊中夹杂薪资试探）
  → 缓解: 低置信度（<0.7）时标记需要 HR 确认；路由矩阵中 `general_chat` 和 `info_query` 作为通用兜底场景

- **[R2] Mock 到真实 API 的切换**: Mock 数据结构可能与真实 BOSS 直聘 API 返回不一致
  → 缓解: Mock 数据设计时尽量参照公开的 BOSS 直聘企业版接口文档；切换前做一轮接口适配测试

- **[R3] DeepSeek API 稳定性**: 依赖外部 LLM 服务，可能遇到限流、超时、模型版本变更
  → 缓解: Provider 层统一做重试 + 降级处理；工厂模式支持快速切换到备用 Provider

- **[R4] 多候选人并发**: LangGraph 单线程实例处理多候选人时可能 State 混淆
  → 缓解: 使用 LangGraph 的 `thread_id` 机制隔离不同候选人的会话状态；MemorySaver 按 thread 隔离

- **[R5] 路由矩阵组合爆炸**: 8 阶段 × 10 场景 = 80 个格子，维护成本随业务增长
  → 缓解: 当前实际有工具映射的仅约 20 个格子（大部分为 `—`）；新增场景时只需追加一行

## Open Questions

- BOSS 直聘真实 API 的认证方式（OAuth / API Key / Session Cookie）待后续明确
- 候选人简历的格式多样性（PDF/图片/在线简历）是否需要额外的解析层
- 是否需要多 HR 账号的权限隔离（当前假设单 HR 场景）
- 评分结果的持久化存储方案（SQLite / Postgres）待后续阶段决定
