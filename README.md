# BOSS 直聘招聘人事 Agent v3

模拟 BOSS 直聘 HR 招聘官的 AI Agent，基于 **v3 单 Agent 技能运行时**（Python + LLM Tool-Use），事件驱动，4 阶段自动流水线。

## 架构

```
candidate_msg / interview_completed / hr_decision
       │
       ▼
┌──────────────────────────────────────────────┐
│  SessionManager.run(cid, event, handler)      │
│    ├─ SessionStore.load_state(cid)            │
│    ├─ Agent.turn(state, event)                │
│    │    ├─ SkillRegistry.for_stage(stage)     │
│    │    ├─ run_skill(skill, ctx, provider)    │
│    │    │    └─ LLM tool_use() loop           │
│    │    │    └─ required-tools 校验            │
│    │    └─ advance_stage + auto-chain         │
│    └─ SessionStore.save_state(new_state)      │
└──────────────────────────────────────────────┘
```

## 4 阶段流水线

```
screen ──pass──▶ pre_interview ──advance──▶ interview ──pass──▶ decide
  │                    │                        │                │
  └── fail ────────────┴── fail ────────────────┘                │
                                                                 │
                                                            eliminated
```

| 阶段 | 中文 | 职责 | 必调工具 |
|------|------|------|----------|
| `screen` | 筛选+沟通 | 打招呼/FAQ/索要简历/JD匹配/通知 | get_candidate_resume, match_jd |
| `pre_interview` | 待面试 | 主动通知/建议时间/安排面试 | schedule_interview |
| `interview` | 面试 | Agent自主面试：出题→问答→评分 | resume, send_message×3, save_score |
| `decide` | 终局 | 汇总评分→建议→等HR人工闸 | 无 |

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# Web 控制台（Chat | Trace | Test Bank），:8080
python -m web.server                    # 从 src/ 运行

# CLI（单次调用）
python src/cli.py -c resume_01 -i "帮我看看这位候选人的简历匹配度"

# 测试
python -m pytest -m "not slow and not requires_api_key"   # 109 个快速测试
python -m pytest -m slow                                   # Live API 测试
```

## 项目结构

```
├── src/
│   ├── runtime/          # 核心运行时
│   │   ├── agent.py      # Agent.turn() 单轮编排
│   │   ├── agent_loop.py # LLM tool-use 循环 + required-tools 校验
│   │   ├── session_manager.py  # 会话串行化管理
│   │   ├── session_store.py    # 文件持久化 (state.json)
│   │   └── memory.py     # 上下文 token 预算折叠
│   ├── skills/           # 4 个技能 (SKILL.md)
│   │   ├── screen/SKILL.md
│   │   ├── pre_interview/SKILL.md
│   │   ├── interview/SKILL.md
│   │   └── decide/SKILL.md
│   ├── tools/            # 19 个工具 (5 模块)
│   │   ├── candidates.py # 候选人操作
│   │   ├── communication.py  # 消息沟通
│   │   ├── resume.py     # 简历/评分
│   │   ├── interview.py  # 面试操作
│   │   └── pipeline.py   # 流程统计
│   ├── llm/              # LLM Provider 层
│   │   ├── deepseek.py   # DeepSeek (OpenAI function-calling)
│   │   ├── mock.py       # Mock (确定性测试)
│   │   └── scripted.py   # 脚本化 (测试 seam)
│   ├── pipeline/         # 阶段机
│   │   └── stage_machine.py
│   ├── web/              # Web 控制台
│   │   ├── server.py     # FastAPI + WebSocket
│   │   └── static/index.html
│   ├── config/           # 配置加载
│   └── cli.py            # CLI 入口
├── tests/                # 测试 (109 快速 + 慢速)
├── sessions/             # 会话数据持久化
├── openspec/             # 规格文档
└── docs/                 # 文档
```

## 配置

`.env` 文件：

```bash
LLM_PROVIDER=deepseek       # mock | deepseek
DEEPSEEK_API_KEY=sk-xxx
LOG_LEVEL=INFO
WEB_RELOAD=true             # 开发热重载
```

## 文档

- **工作流程**: `docs/agent-workflow.html` — 可视化架构图
- **规格文档**: `openspec/specs/` — 各子系统规格
- **变更记录**: `openspec/changes/archive/` — 已归档变更
