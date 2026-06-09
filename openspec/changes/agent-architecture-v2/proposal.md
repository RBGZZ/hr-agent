## Why

当前 LangGraph 使用单一 ToolDispatcher 通用调度所有场景，参数硬编码，阶段枚举简陋，无法支持模拟面试等高级交互。工具系统无统一注册机制，16 人题库无法被 Agent 主动查询。Web 前端缺乏工具调用细节和题库浏览能力。需要系统性重构架构，将通用流水线升级为场景专属工作流，建立统一工具体系，并增强可视化测试能力。

## What Changes

- **5 个场景专属工作流**替代通用 ToolDispatcher：消息工作流、简历筛选、面试邀约、面试反馈、模拟面试（**BREAKING**: 移除 tool_dispatcher.py）
- **3 个独立评分节点**替代单一 ScoreNode：简历评分、技术面评分、HR面评分（**BREAKING**: 移除 score.py）
- **LLM 模拟面试**：DeepSeek(面试官) ↔ Qwen(候选人) 多轮动态对话，轮数由面试官自主判断
- **EntryNode 增强**为会话感知层：自动获取候选人信息 + 检测简历状态 + 无简历时主动邀请发送
- **工具系统重构**：ToolRegistry 统一注册 + @tool 装饰器 + CandidateStore 题库数据源 + ToolResult 标准化返回 + 参数从 AgentState 动态注入
- **Web UI 重构**：三栏布局（聊天/轨迹/题库）+ Test Bank 浏览 16 简历+16 JD + 工具调用详情卡片 + REST API
- **阶段枚举扩展**：从 8 阶段升级为 10 阶段（新增 resume_received, resume_screening, tech_interview, hr_interview；移除 resume_sent, screening, pending_interview, interviewed）

## Capabilities

### New Capabilities
- `scene-workflows`: 5 个场景专属工作流节点，每个内置自己的工具调用和路由逻辑
- `llm-interview-sim`: 双 LLM 模拟面试，Qwen 扮演候选人，DeepSeek 扮演面试官，动态轮数
- `tool-registry`: 统一工具注册中心，@tool 装饰器自动注册，CandidateStore 题库驱动 Mock 行为
- `web-test-console`: 增强 Web 界面，Test Bank 题库浏览器 + 工具调用参数/结果展示 + 一键候选人切换

### Modified Capabilities
<!-- 新架构，不修改现有 spec -->

## Impact

- 新增: `src/tools/` (registry + datastore + 5 工具文件 + mock/ 目录)
- 新增: `src/graph/nodes/workflows/` (5 个场景工作流)
- 新增: `src/graph/nodes/scores/` (2 个评分节点)
- 新增: `src/web/static/app.js`, `src/web/static/style.css` (从 index.html 拆分)
- 修改: `src/graph/state.py` (Stage 枚举 + 新 state 字段)
- 修改: `src/graph/graph.py` (新节点图 + 增强 stream_graph)
- 修改: `src/graph/edges.py` (新条件路由)
- 修改: `src/graph/nodes/entry.py` (会话感知增强)
- 修改: `src/graph/nodes/scene_router.py` (输出 workflow 目标)
- 修改: `src/web/server.py` (REST API + 增强 WebSocket)
- 修改: `src/web/static/index.html` (完整重写三栏布局)
- 移除: `src/graph/nodes/tool_dispatcher.py`, `src/graph/nodes/score.py`
- 保留兼容: `src/mcp_server/` (MCP Server 自动从 ToolRegistry 生成)
