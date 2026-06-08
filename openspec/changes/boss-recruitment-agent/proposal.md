## Why

BOSS直聘是目前国内主流的招聘平台，HR每天需要在平台上处理大量候选人的沟通、简历筛选、面试安排等工作。这些操作重复性高、场景模式固定，但现有工具缺乏智能化支持——HR需要在不同候选人之间频繁切换，手动判断每个候选人的招聘阶段并采取对应操作。

本项目构建一个招聘人事 Agent，自动感知候选人的招聘阶段和对话上下文，精准调用对应工具（消息收发、简历解析、面试安排等），并通过 LLM 进行多环节的候选人语义评分，将 HR 从重复性操作中解放出来，专注于高价值的招聘决策。

## What Changes

- **新增** LangGraph 编排引擎：以状态图方式编排招聘工作流，支持 6 个运行时节点的条件路由和多轮循环
- **新增** MCP Server 工具层：暴露 5 大类（候选人操作、沟通操作、简历操作、面试操作、流程操作）共 15+ 个工具接口，当前阶段全部 Mock 实现，接口签名预留真实 API 对接
- **新增** LLM Provider 抽象层：定义 `ILLMProvider` 接口，当前接入 DeepSeek API，通过工厂模式支持未来切换 OpenAI/Claude 等模型
- **新增** 场景感知路由：基于"招聘阶段 (8个) × 场景意图 (10个)"的二维路由矩阵，自动决策工具调用
- **新增** 多环节语义评分：在简历筛选和面试反馈环节，由 LLM 对候选人进行语义评分
- **新增** 外部化路由配置：路由矩阵和回复策略模板存储在 YAML 配置文件中，独立于代码逻辑，便于调整

## Capabilities

### New Capabilities
- `scene-routing`: 场景识别与路由 — 根据候选人招聘阶段和对话上下文，LLM 自动识别当前场景并查询路由矩阵决定工具调用
- `candidate-communication`: 候选人沟通 — 消息收发、对话历史获取、主动打招呼，支持多候选人并发会话管理
- `resume-screening`: 简历筛选与评分 — 简历解析、JD 匹配度分析、候选人综合语义评分
- `interview-scheduling`: 面试安排 — 面试邀约、时间协调、面试反馈收集
- `pipeline-tracking`: 招聘流程跟踪 — 候选人阶段管理、状态迁移、流程统计
- `llm-scoring`: LLM 多环节语义评分 — 在筛选和面试环节调用 LLM 进行候选人评估，评分结果可追溯

### Modified Capabilities
<!-- No existing capabilities to modify — greenfield project -->

## Impact

- **新增目录**: `src/graph/` (LangGraph 编排), `src/mcp_server/` (MCP 工具服务), `src/llm/` (LLM Provider), `src/config/` (路由配置)
- **新增依赖**: `langgraph`, `deepseek-sdk` (或 openai-compatible SDK), `mcp` (Python MCP SDK), `pyyaml`
- **接入层**: 当前以 CLI 为主，架构预留 Web Chat / 飞书 Bot / 企微 Bot 接口
- **无破坏性变更**: 绿色项目，不影响已有代码
