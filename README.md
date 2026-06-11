# BOSS 直聘招聘人事 Agent v3

模拟 BOSS 直聘 HR 招聘官的 AI Agent，基于 **v3 单 Agent 技能运行时**（Python + LLM Tool-Use）。事件驱动、4 阶段自动流水线、三层记忆系统、required-tools 校验 + 人工闸。

## 架构全景

```
candidate_msg / interview_completed / hr_decision
       │
       ▼
┌──────────────────────────────────────────────────────────────┐
│  SessionManager.run(cid, event, handler)                     │
│    ├─ SessionStore.load_state(cid)     ← L1/L2/L3 加载      │
│    ├─ handler 预加载: profile(name+resume+JD)                │
│    ├─ Agent.turn(state, event)                               │
│    │    ├─ 上下文装配: stage + resume + jd_info + conv + refs│
│    │    ├─ SkillRegistry.for_stage(stage)                    │
│    │    ├─ run_skill(skill, ctx, provider)                   │
│    │    │    └─ LLM tool_use() loop (≤10 iter)               │
│    │    │    └─ allowlist 强校验                              │
│    │    │    └─ required-tools 门 (非 stay 拦截)             │
│    │    └─ advance_stage() → 自动链式推进 (≤4 turns)         │
│    └─ 持久化: conv→L3 memory.jsonl, scores→state, state→L1  │
└──────────────────────────────────────────────────────────────┘
```

### 三层记忆系统

| 层级 | 存储 | 内容 |
|------|------|------|
| **L1** | `sessions/{cid}/state.json` | current_stage, scores, records, pending, compaction |
| **L2** | `sessions/{cid}/profile.json` | name, 结构化简历 (skills/experience/education), 目标 JD |
| **L3** | `sessions/{cid}/memory.jsonl` | 完整对话历史 (JSONL 追加, 全量保留) |

> L1/L2 原子写入 (.tmp → os.replace), L3 追加写入。L2 简历数据在 handler 中首次访问时缓存，turn 前直接注入上下文 — LLM 无需工具调用即可看到结构化简历。双源策略: 上下文数据 + get_candidate_resume 工具返回交叉验证。

## 4 阶段流水线

```
screen ──pass──▶ pre_interview ──advance──▶ interview ──pass──▶ decide
  │                    │                        │                │
  └── fail ────────────┴── fail ────────────────┘                │
  任意阶段 fail 直接跳到 decide                                   │
                                                            eliminated
```

| 阶段 | 技能 | 职责 | allowed-tools | required-tools |
|------|------|------|---------------|----------------|
| `screen` | 筛选+沟通 | 打招呼/FAQ/索要简历/JD 匹配/通知结果 | send_message, get_candidate_resume, match_jd | get_candidate_resume, match_jd |
| `pre_interview` | 面试协调 | 通知通过/建议时间/安排面试 | send_message, schedule_interview, get_conversation_history | schedule_interview |
| `interview` | Agent 自主面试 | 回顾简历→出题→3-5轮问答→评分→通知 | send_message, get_candidate_resume, save_score | get_candidate_resume, send_message×3, save_score |
| `decide` | 终局决策 | 汇总评分→向 HR 呈现建议→等人工闸 | 无默认工具 | 无 |

### 人工闸

- `send_offer` / `send_rejection` **仅在 `hr_decision` 事件那一轮临时授予**
- 唯一触发路径: `POST /api/candidates/{cid}/decision` → `{decision: "offer" | "reject"}`
- 发送后本轮结束，下轮自动收回
- H2 校验: `decision` 端点要求 `state.pending == "hr_decision"`; `interview-complete` 要求 `stage == "interview"`

### 阶段转换规则

| 当前阶段 | stay | pass / advance | fail |
|----------|------|----------------|------|
| screen | screen | pre_interview | decide |
| pre_interview | pre_interview | interview | decide |
| interview | interview | decide | decide |
| decide | decide | decide | decide |

## 快速开始

### 环境要求

- Python ≥ 3.11
- pip

### 安装

```bash
git clone https://github.com/RBGZZ/hr-agent.git
cd hr-agent
pip install -r requirements.txt
```

### 配置

项目根目录 `.env` 文件:

```bash
# LLM Provider: mock | deepseek
LLM_PROVIDER=mock

# DeepSeek (仅在 LLM_PROVIDER=deepseek 时需要)
DEEPSEEK_API_KEY=sk-xxx

# 日志
LOG_LEVEL=INFO

# 开发热重载 (Web 服务器)
WEB_RELOAD=true
```

### 运行

```bash
# Web 控制台 (三栏: Chat | Trace | Test Bank) → http://localhost:8080
python -m web.server                    # 从 src/ 运行

# CLI 单次调用
python src/cli.py -c resume_01 -i "帮我看看这位候选人的简历匹配度"

# 运行测试
python -m pytest -m "not slow and not requires_api_key"   # 109 个快速测试 (mock, 10s)
python -m pytest -m slow                                   # Live API 测试 (需 API key)
```

## 项目结构

```
├── src/
│   ├── runtime/               # 核心运行时
│   │   ├── agent.py           # Agent.turn() 单轮编排
│   │   ├── agent_loop.py      # run_skill() — LLM tool-use 循环 + required-tools 校验
│   │   ├── session_manager.py # asyncio.Lock per-cid 串行化
│   │   ├── session_store.py   # L1 state.json + L2 profile.json + L3 memory.jsonl
│   │   └── skill_registry.py  # SkillRegistry — 解析 SKILL.md + 技能调度
│   ├── skills/                # 4 个技能 (YAML frontmatter + Markdown)
│   │   ├── screen/SKILL.md
│   │   ├── pre_interview/SKILL.md
│   │   ├── interview/SKILL.md
│   │   ├── decide/SKILL.md
│   │   ├── _shared/references/faq.md
│   │   └── loader.py          # 解析 + Registry 工厂
│   ├── tools/                 # 19 个工具 (5 模块)
│   │   ├── __init__.py        # @tool 装饰器 + ToolRegistry 单例
│   │   ├── base.py            # ToolResult/ToolCall
│   │   ├── schemas.py         # TOOL_SCHEMA_MAP + FINISH_TOOL (OpenAI function schema)
│   │   ├── datastore.py       # CandidateStore — Mock 数据源 (16 简历 + 16 JD)
│   │   ├── candidates.py      # 候选人工具 (5)
│   │   ├── communication.py   # 沟通工具 (5)
│   │   ├── resume.py          # 简历/评分工具 (3)
│   │   ├── interview.py       # 面试工具 (3)
│   │   ├── pipeline.py        # 流程统计工具 (3)
│   │   └── interview_source.py # Mock 面试记录生成
│   ├── llm/                   # LLM Provider 层
│   │   ├── base.py            # ILLMProvider 抽象接口
│   │   ├── deepseek.py        # DeepSeekProvider (OpenAI function-calling 桥接)
│   │   ├── mock.py            # MockLLMProvider (确定性, finish(stay))
│   │   ├── scripted.py        # ScriptedProvider (测试 seam)
│   │   └── factory.py         # get_llm_provider() 工厂
│   ├── pipeline/              # 阶段机
│   │   └── stage_machine.py   # advance_stage() — 4 阶段转换
│   ├── web/                   # Web 控制台
│   │   ├── server.py          # FastAPI + WebSocket, 10 REST 端点
│   │   └── static/index.html  # Chat UI (三栏布局)
│   ├── mcp_server/            # MCP Server
│   │   └── server.py          # 工具列表自动从 ToolRegistry 生成
│   ├── config/                # 配置
│   │   ├── loader.py          # YAML 加载 + ${ENV:default} 占位符
│   │   ├── settings.yaml      # LLM/agent/logging 配置
│   │   └── logging_setup.py   # 结构化日志 + audit.jsonl
│   └── cli.py                 # CLI 入口
├── tests/                     # pytest (109 快速 + 慢速)
│   └── test_data/fixtures/    # 16 简历 + 16 JD 题库
├── sessions/                  # 会话持久化目录
├── logs/                      # 审计日志
├── openspec/                  # 规格文档 + 变更记录
├── docs/                      # 文档
│   └── agent-workflow.html    # 架构可视化全景图
├── .env                       # 环境变量
├── requirements.txt
└── README.md
```

## REST API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | Web Chat UI |
| GET | `/api/candidates` | 列出所有候选人 |
| GET | `/api/candidates/{cid}` | 候选人详情 + 简历 |
| GET | `/api/candidates/{cid}/session` | Session 视图 (stage/pending/scores/memory) |
| GET | `/api/candidates/{cid}/conversation` | 对话历史 (L3 memory.jsonl) |
| POST | `/api/candidates/{cid}/interview-complete` | 提交面试记录 → 触发评分 (H2: stage=interview) |
| POST | `/api/candidates/{cid}/decision` | HR 决策 offer/reject (H2: pending=hr_decision) |
| POST | `/api/candidates/{cid}/mock-interview` | 生成 mock 面试记录 (开发用) |
| GET | `/api/jds` | 列出所有 JD |
| GET | `/api/jds/{jd_id}` | JD 详情 |
| WS | `/ws/chat/{cid}` | 实时聊天 (hr_input / send_resume / ping) |

## 事件门

| 事件 | 通道 | 触发 |
|------|------|------|
| `candidate_msg` | WebSocket `/ws/chat/{cid}` 或 CLI | 候选人发送消息 |
| `interview_completed` | REST POST `/api/candidates/{cid}/interview-complete` | 提交面试记录 |
| `hr_decision` | REST POST `/api/candidates/{cid}/decision` | HR 点击 offer/reject |

## 双 Persona

- **Web 控制台**: 操作者扮演**候选人** — WebSocket 发 `hr_input`, Agent 回复显示为 HR 气泡 (靠右)
- **CLI**: 操作者扮演 **HR** — `cli.py` 发 `candidate_msg` 事件, Agent 按当前技能处理

## 配置参考

`src/config/settings.yaml` 主要配置项:

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `llm.provider` | `mock` | LLM Provider (mock / deepseek) |
| `agent.max_tool_iterations` | 10 | tool-use 循环最大迭代 |
| `agent.max_chain_turns` | 4 | 自动链式推进最大轮数 |
| `logging.audit_path` | `logs/audit.jsonl` | 审计日志路径 |

支持 `${ENV:default}` 占位符语法。

## 开发指南

1. **新增工具**: 在对应模块用 `@tool` 装饰器注册 → 在 `tools/schemas.py` 补 OpenAI function schema
2. **修改技能**: 编辑 `src/skills/<stage>/SKILL.md` (YAML frontmatter + Markdown body)
3. **运行测试**: 改完跑 `pytest -m "not slow and not requires_api_key"` (确定性, ~10s 完成)
4. **涉及 LLM 行为**: 再跑 `pytest -m slow`

## 技术栈

- **语言**: Python ≥ 3.11
- **Web 框架**: FastAPI + Uvicorn + WebSocket
- **LLM**: DeepSeek (OpenAI function-calling 兼容) / Mock
- **技能格式**: YAML frontmatter + Markdown
- **持久化**: JSON 文件 (state) + JSONL 文件 (memory)
- **MCP**: MCP Server 自动工具暴露

## 文档

- **架构全景图**: `docs/agent-workflow.html` — 可视化架构 (三层记忆/上下文装配/tool-use循环/阶段转换/API/数据流/目录地图)
- **规格文档**: `openspec/specs/` — 各子系统规格
- **变更记录**: `openspec/changes/archive/` — 已归档变更
