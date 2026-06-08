## 1. 项目骨架搭建

- [ ] 1.1 创建项目目录结构（`src/graph/`, `src/mcp_server/`, `src/llm/`, `src/config/`, `tests/`）
- [ ] 1.2 创建 `pyproject.toml` 或 `requirements.txt`，添加依赖：`langgraph`, `openai`（DeepSeek 兼容）, `mcp`, `pyyaml`, `pytest`
- [ ] 1.3 创建各模块的 `__init__.py` 文件

## 2. State 和枚举定义

- [ ] 2.1 实现 `src/graph/state.py`：定义 `AgentState(TypedDict)` 包含会话身份、候选人快照、对话上下文、场景识别、工具调用、评分结果、最终输出等全部字段
- [ ] 2.2 实现 `Stage` 枚举（8 个招聘阶段）、`SceneType` 枚举（10 个场景类型）、`IntentType` 枚举（3 个意图来源）

## 3. LLM Provider 抽象层

- [ ] 3.1 实现 `src/llm/base.py`：定义 `ILLMProvider` 抽象基类，包含 `chat()`, `score_candidate()`, `match_jd()`, `summarize_conversation()` 四个抽象方法
- [ ] 3.2 实现 `src/llm/deepseek.py`：`DeepSeekProvider` 类，基于 openai-compatible SDK 调用 DeepSeek API，实现全部四个方法
- [ ] 3.3 实现 `src/llm/factory.py`：`LLMProviderFactory` 工厂类，支持按名称注册和创建 Provider 实例，未注册名称抛出 `ValueError`
- [ ] 3.4 实现 `src/llm/mock.py`：`MockLLMProvider` 类用于测试，返回固定 JSON 响应（可选）

## 4. MCP Server 工具层（全部 Mock 实现）

- [ ] 4.1 搭建 MCP Server 框架（`src/mcp_server/server.py`），注册工具列表
- [ ] 4.2 实现候选人操作工具：`get_candidate_state`, `search_candidates`, `update_candidate_stage`, `add_candidate_tag`, `get_candidate_resume`
- [ ] 4.3 实现沟通操作工具：`send_message`, `get_conversation_history`, `send_greeting`
- [ ] 4.4 实现简历操作工具：`parse_resume`, `match_jd`, `save_score`
- [ ] 4.5 实现面试操作工具：`schedule_interview`, `get_interview_feedback`, `cancel_interview`
- [ ] 4.6 实现流程操作工具：`get_pipeline_stats`, `get_stage_history`, `get_upcoming_interviews`
- [ ] 4.7 确保所有 Mock 工具返回签名完整、包含必要字段的数据结构

## 5. 路由配置和回复模板

- [ ] 5.1 创建 `src/config/route_matrix.yaml`：定义 8 阶段 × 10 场景的工具映射表，标记无效组合为 `—`
- [ ] 5.2 创建 `src/config/response_templates.yaml`：为每个场景定义回复策略模板（包含引导语风格、必须包含的信息字段、话术示例）
- [ ] 5.3 创建 `src/config/settings.yaml`：全局配置（LLM provider 选择、API key、模型名称、置信度阈值等）

## 6. LangGraph 节点实现

- [ ] 6.1 实现 `src/graph/nodes/entry.py`：`EntryNode` — 加载候选人状态和对话历史，合并新消息，检测首轮对话
- [ ] 6.2 实现 `src/graph/nodes/scene_router.py`：`SceneRouterNode` — 构建场景识别 Prompt，调用 LLM，解析场景识别结果，低置信度标记
- [ ] 6.3 实现 `src/graph/nodes/tool_dispatcher.py`：`ToolDispatcherNode` — 查询路由矩阵，依次调用 MCP 工具，收集结果，检测阶段迁移条件
- [ ] 6.4 实现 `src/graph/nodes/score.py`：`ScoreNode` — 根据评分类型分发到 `score_candidate()` 或 `match_jd()`，写入 scores 字段
- [ ] 6.5 实现 `src/graph/nodes/response.py`：`ResponseNode` — 收集上下文，加载回复模板，生成最终回复，处理低置信/需决策特殊情况
- [ ] 6.6 实现 `src/graph/nodes/end.py`：`EndNode` — 持久化 State，记录 audit log，返回 `pending_response`

## 7. Graph 组装和条件路由

- [ ] 7.1 实现 `src/graph/edges.py`：定义三个条件路由函数 — `route_after_tools()`（是否需要评分）、`route_after_response()`（是否继续多轮）
- [ ] 7.2 实现 `src/graph/graph.py`：构建 `StateGraph`，注册 6 个节点，设置入口、边和条件路由，`compile(checkpointer=MemorySaver())`
- [ ] 7.3 验证 Graph 编译无错误，所有节点和边的连接正确

## 8. CLI 入口和集成

- [ ] 8.1 实现 `src/cli.py`：命令行入口，支持 `--candidate-id`、`--input` 参数，加载配置，初始化 LLM Provider 和 MCP Client，调用 Graph 并打印结果
- [ ] 8.2 实现配置加载工具：读取 YAML 配置，合并默认值和用户配置

## 9. 测试

- [ ] 9.1 编写 LLM Provider 单元测试（Mock Provider + Factory）
- [ ] 9.2 编写 MCP 工具单元测试（验证每个工具返回 Mock 数据结构正确）
- [ ] 9.3 编写 LangGraph 节点单元测试（Mock 依赖，验证各节点输入输出）
- [ ] 9.4 编写端到端场景测试：模拟"HR 请求筛选简历"完整流程，验证 6 个节点依次执行、最终返回评分结果
- [ ] 9.5 编写低置信度场景测试：验证 `confidence < 0.7` 时回复附加"请确认"提示
- [ ] 9.6 编写不支持的阶段×场景组合测试：验证路由矩阵返回空时的降级行为
