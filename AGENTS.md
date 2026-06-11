# AGENTS.md

BOSS 直聘招聘人事 Agent（`boss-recruitment-agent`）—— 模拟 BOSS 直聘 HR 招聘官的 AI Agent，基于 **v3 单 Agent 技能运行时（Python + LLM Tool-Use）**。Python ≥3.11，`src/` 布局，领域语言为中文。当前对接均为 Mock（无真实 BOSS API）。

## 常用命令

```bash
# Web 控制台（三栏：Chat | Trace | Test Bank），:8080
python -m web.server                    # 从 src/ 运行；WEB_RELOAD=true 开启自动重载
# 等价：cd src && python web/server.py

# CLI（单次调用）
python src/cli.py -c resume_01 -i "帮我看看这位候选人的简历匹配度"

# 测试
python -m pytest -m "not slow and not requires_api_key"   # 101 个快速测试（默认 mock，无需 API key）
python -m pytest -m slow                                   # Live API 测试（需 DEEPSEEK_API_KEY / QWEN_API_KEY）
```

> 运行入口需让 `src/` 在 `sys.path` 上（`conftest.py`、`web/server.py:main()` 已自动处理；手动跑脚本时用 `cd src`）。

## 架构

**单 Agent 技能运行时**（`src/runtime/` + `src/skills/`），事件驱动、阶段→技能→工具→outcome；`SessionManager` 串行化 per-candidate，`SessionStore`（`sessions/<cid>/state.json`）持久化 session state。**`CandidateStore`** 保留作为简历/JD/对话历史的 Mock 数据源。

```
candidate_msg / interview_completed / hr_decision
       │
       ▼
┌─────────────────────────────────────────────┐
│  SessionManager.run(cid, event, handler)     │
│    ├─ SessionStore.load_state(cid)           │
│    ├─ Agent.turn(state, event)               │
│    │    ├─ SkillRegistry.for_stage(stage)    │
│    │    ├─ run_skill(skill, ctx, provider)   │
│    │    │    └─ provider.tool_use() loop     │
│    │    └─ advance_stage + guard             │
│    └─ SessionStore.save_state(new_state)     │
└─────────────────────────────────────────────┘
```

**4 宏阶段**：`communicate → screen → interview → decide`（+ `eliminated` 作 decide 产出）。outcome ∈ {stay, advance, pass, fail}。定义见 `pipeline/stage_machine.py`。

**4 技能**（`src/skills/<stage>/SKILL.md`，YAML frontmatter + Markdown 正文）：
- `communicate`：打招呼、答疑、索要简历（allowed-tools: send_message, get_candidate_resume）
- `screen`：简历→JD 匹配评分，产出 pass/fail（allowed-tools: get_candidate_resume, match_jd）
- `interview`：约面/物流 + 面试评分（allowed-tools: schedule_interview, get_interview_feedback）
- `decide`：向 HR 呈现终局建议（allowed-tools: [] —— **默认无发送工具**）

**人工闸**：`send_offer` / `send_rejection` 仅在 `hr_decision` 事件那一轮由 `Agent.turn()` 临时授予 decide 技能；其余任何时候都不存在。`POST /api/candidates/{cid}/decision` 是唯一触发路径。

**事件门**（`src/web/server.py`）：
- `WebSocket /ws/chat/{cid}`：候选人聊天（`candidate_msg` 事件）
- `POST /api/candidates/{cid}/interview-complete`：提交面试记录，触发评分
- `POST /api/candidates/{cid}/decision`：HR 决策（传 `offer` 或 `reject`）
- `GET /api/candidates/{cid}/session`：session 视图（stage, pending, scores, memory）

### 双 persona（重要）
- **Web 控制台** = 操作者扮演**候选人** → WebSocket 发 `hr_input`，Agent 回复显示为 HR 气泡（靠右）。候选人气泡靠左。
- **CLI** = 操作者扮演 **HR** → `cli.py` 发 `candidate_msg` 事件，Agent 按当前 stage 技能处理并打印 reply/stage/skill/outcome。

## 工具系统
- `src/tools/`：`@tool` 装饰器自动注册到全局 **ToolRegistry**，共 **19 个工具**（candidates 5 / communication 5 / resume 3 / interview 3 / pipeline 3）。返回标准化 `ToolResult`，异步。
- `src/tools/schemas.py`：**`TOOL_SCHEMA_MAP`** — 所有工具的 OpenAI function-calling schema，供 DeepSeek `tool_use` 桥接和 MCP Server 共用。新增工具后需在此手动补 schema。
- **CandidateStore** (`tools/datastore.py`)：Mock 数据源，加载 `tests/test_data/fixtures/` 的 **16 简历 + 16 JD** 题库；`send_message` 还会模拟候选人自动回复。
- `src/mcp_server/server.py`：MCP Server，工具列表从 `TOOL_SCHEMA_MAP` 生成。

## LLM 层 (`src/llm/`)
- 抽象 `ILLMProvider` + 工厂 + **`tool_use()`**（驱动 v3 agent loop）；实现：`MockLLMProvider`（固定 `finish(stay)`，无工具调用）、`DeepSeekProvider`（OpenAI function-calling 桥接 + `TOOL_SCHEMA_MAP`）。
- 经 `graph/provider.get_llm_provider()` 单例获取，由 `settings.yaml` 的 `llm.provider` 决定。
- **模拟面试**：`tools/interview_source.py:generate_mock_interview` 生成 `InterviewRecord`（含 transcript），通过 `POST /api/candidates/{cid}/interview-complete` 提交触发 interview 技能评分分支。Mock 模式下不涉及跨模型调用。

## 配置与环境
- `src/config/settings.yaml`：LLM/agent/logging 配置。YAML 支持 `${ENV:default}` 占位符。
- `.env`：`LLM_PROVIDER=mock|deepseek`、`DEEPSEEK_API_KEY`、`QWEN_API_KEY`/`QWEN_BASE_URL`、`SKIP_INTERVIEW_SIM=true`（开发跳过昂贵的双 LLM 面试）、`LOG_LEVEL`。

## 规约 / 注意事项
- **改完跑** `pytest -m "not slow and not requires_api_key"`（默认 mock，确定性，10s 内）。涉及 LLM 行为再跑 `-m slow`。
- 新增工具：加 `@tool` 装饰器即自动注册，然后在 `src/tools/schemas.py:TOOL_SCHEMA_MAP` 手动补 OpenAI function-calling schema。
