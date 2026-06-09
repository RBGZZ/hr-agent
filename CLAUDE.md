# CLAUDE.md

BOSS 直聘招聘人事 Agent（`boss-recruitment-agent`）—— 模拟 BOSS 直聘 HR 招聘官的 AI Agent，基于 **LangGraph + MCP + LLM(DeepSeek)**。Python ≥3.11，`src/` 布局，领域语言为中文。当前对接均为 Mock（无真实 BOSS API）。

## 常用命令

```bash
# Web 控制台（三栏：Chat | Trace | Test Bank），:8080
python -m web.server                    # 从 src/ 运行；WEB_RELOAD=true 开启自动重载
# 等价：cd src && python web/server.py

# CLI（单次调用）
python src/cli.py -c resume_01 -i "帮我看看这位候选人的简历匹配度"

# 测试
python -m pytest -m "not slow and not requires_api_key"   # 99 个快速测试（默认 mock，无需 API key）
python -m pytest -m slow                                   # Live API 测试（需 DEEPSEEK_API_KEY / QWEN_API_KEY）
python -m pytest tests/test_e2e.py -q                      # 端到端图流程
```

> 运行入口需让 `src/` 在 `sys.path` 上（`conftest.py`、`web/server.py:main()` 已自动处理；手动跑脚本时用 `cd src`）。

## 架构

**两个独立编译的图**，同进程、各自入口、各自 `MemorySaver`；**`CandidateStore` 是 stage/scores/InterviewRecord/report 的唯一真相源**（接口化，未来可换 DB），entry 以 store 为准读 stage、各节点写回 store。

**① 对话交流 Agent**（`graph/graph.py` → `graph_app`，实时·消息/WebSocket 驱动）：
```
entry → scene_router → {message | resume_screen→resume_score | interview_invite} → response → end
```
- **entry**：拉候选人信息、检简历、按 persona 记录消息角色、无简历主动索要；**stage 一律以 store 为准**。
- **scene_router**：LLM 识别 10 种场景 → workflow 映射（`config/route_matrix.yaml`）。
- **workflow**：`message` / `resume_screen`(→`resume_score`，≥60 写回 store→tech_interview) / `interview_invite`。
- **response**：LLM 生成候选人可见回复；终局阶段（offer_pending/eliminated）改为面向 HR 呈现建议，**offer/拒信由人工发送，绝不自动发**。

**② 面试评分 Agent**（`graph/interview_graph.py` → `interview_app`，异步·REST 触发）：
```
ingest_record → interview_score → report
```
- 纯消费 `InterviewRecord`（type/transcript/feedback），复用 `provider.score_candidate` 出 score+verdict(阈值60)+report，经 `pipeline/rules.py:next_stage` 写回 store（**拉模式**：只写 store，不主动通知对话图）。
- 触发 `POST /api/interviews/{id}/score`；dev 面试来源 `tools/interview_source.py`（生产换真人反馈，记录契约不变）。另有 `POST /api/candidates/{cid}/mock-interview` 造记录、`GET /api/candidates/{cid}/pipeline` 读 stage/分。

### 双 persona（重要）
图同时服务两类操作者，靠 `state["intent"]` 区分，**每轮由调用方显式设置**：
- **Web 控制台** = 操作者扮演**候选人** → `intent="candidate_msg"`（`web/server.py:_build_initial_state`）。entry 以 `role=candidate` 记录；`message_workflow` 不再把候选人的话当 HR 外发，HR 回复由 `response` 生成。UI 约定：候选人气泡靠左，HR Agent 气泡靠右。
- **CLI** = 操作者扮演 **HR** → `intent="hr_active"`（`cli.py`）。entry 以 `role=hr` 记录；`message_workflow` 调 `send_message` 外发。

`scene_router` 只在调用方未提供 intent 时才用 LLM 猜测的 intent（`state.get("intent") or result["intent"]`）。

### 阶段（Stage，共 8 个）
`new_greeting → communicating → resume_received → resume_screening → tech_interview → hr_interview → offer_pending`，外加 `eliminated`。定义见 `graph/state.py`。
（注：archive 中 proposal 写的"10 阶段"是笔误；v2 相对 v1 是增 4 删 4、净 8。）

## 工具系统
- `src/tools/`：`@tool` 装饰器自动注册到全局 **ToolRegistry**，共 **17 个工具**（candidates 5 / communication 3 / resume 3 / interview 3 / pipeline 3）。返回标准化 `ToolResult`，异步。
- **CandidateStore** (`tools/datastore.py`)：Mock 数据源，加载 `tests/test_data/fixtures/` 的 **16 简历 + 16 JD** 题库；`send_message` 还会模拟候选人自动回复。
- `src/mcp_server/server.py`：MCP Server，工具**自动从 ToolRegistry 生成**（不手写工具列表）。

## LLM 层 (`src/llm/`)
- 抽象 `ILLMProvider` + 工厂；实现：`MockLLMProvider`（固定假数据，无规则）、`DeepSeekProvider`（OpenAI 兼容 SDK）。
- 经 `graph/provider.get_llm_provider()` 单例获取，由 `settings.yaml` 的 `llm.provider` 决定。
- **模拟面试是跨模型的**：DeepSeek 演面试官 ↔ **Qwen 演候选人**，≤8 轮，面试官输出 `DONE` 结束（`interview_sim_workflow.py`）。Qwen 同时是测试 Judge（`tests/judge/`）。

## 配置与环境
- `src/config/*.yaml`：`settings.yaml`（LLM/agent/logging）、`route_matrix.yaml`（场景→workflow）、`response_templates.yaml`（各场景回复模板）。YAML 支持 `${ENV:default}` 占位符。
- `.env`：`LLM_PROVIDER=mock|deepseek`、`DEEPSEEK_API_KEY`、`QWEN_API_KEY`/`QWEN_BASE_URL`、`SKIP_INTERVIEW_SIM=true`（开发跳过昂贵的双 LLM 面试）、`LOG_LEVEL`。

## 规约 / 注意事项
- **改完跑** `pytest -m "not slow and not requires_api_key"`（默认 mock，确定性，10s 内）。涉及 LLM 行为再跑 `-m slow`。
- 新增工具：加 `@tool` 装饰器即自动注册，无需改 registry；MCP 端的 `TOOL_SCHEMA_MAP` 仍需手动补 schema。
- 流程开发用 OpenSpec：`openspec/changes/`，完成后归档至 `openspec/changes/archive/`。当前架构源自已归档的 `agent-architecture-v2`。
- **遗留代码**：`src/mcp_server/tools/*` 是 v1 的同步 Mock 工具（返回 raw dict、硬编码 `c001/张三`、旧阶段名），**已被 `src/tools/` + ToolRegistry 取代**，仅被 `tests/test_mcp_tools.py` / `tests/test_mcp_candidates.py` 引用，App 不再使用。可考虑整体删除。
