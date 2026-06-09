## Why

v2 把 Agent 拆成两张图（对话 + 面试评分），关注点分离了，但带来双图协调成本，且"一个候选人一条记忆主线"的连贯性被切碎。随着目标转向**全流程自动化 + 未来 Agent 自动面试 + 并发多会话隔离**，更需要一个统一、会话隔离、按阶段自主工作的单 Agent。v3 回到单 Agent，但用「阶段状态机 + 按阶段加载 SKILL.md 技能 + LLM 工具循环」重新组织，取代 v1 的 scene 路由与 v2 的双图。

## What Changes

- **Runtime 从确定性图 → LLM 工具使用 Agent**：当前阶段的 `SKILL.md` 作系统提示 + 该阶段 `allowed-tools`，LLM 自主调工具直至阶段目标达成。**BREAKING**
- **官方 Anthropic SKILL.md 格式的项目内技能**：`src/skills/<name>/SKILL.md`（frontmatter `name`/`description`/`allowed-tools` + Markdown 正文）；**确定性 stage→skill 加载**（非 LLM 描述发现）；横切关注集中在共享 `src/skills/_shared/references/`，loader 注入。**BREAKING**
- **阶段简化 8 → 4**：`communicate` / `screen` / `interview` / `decide`（`eliminated` 成为 decide 的产出；技术面/HR 面用 round 字段区分，同一 interview skill）。**BREAKING**
- **scene 机制整体退役**：移除 `scene_router` / `route_matrix.yaml` / `response_templates.yaml` / `SceneType`，内容并入 SKILL.md 正文。**BREAKING**
- **事件驱动统一入口**：`run(candidate_id, event)`，`event ∈ {candidate_msg, interview_completed, hr_decision}`；面试的异步性由"另一种事件进同一会话"承载，不再需要第二个 Agent；未来自动面试复用 `interview_completed` 门。
- **结构化迁移 + 护栏**：每轮 skill 产出 `finish(outcome)`；`pipeline.next_stage(stage, outcome)` + 护栏校验（如 advance→screen 必须 store 真有简历）改写 `session.current_stage`。
- **人工闸 = 事件授予工具**：`send_offer`/`send_rejection` 仅在 `hr_decision` 事件那一轮临时授予，Agent 平时物理发不出。
- **会话 / 并发 / 记忆**：一候选人一会话一目录；`SessionManager` 按会话串行锁（跨会话并行、信息隔离）；**file-backed 跨重启持久**；记忆为 append-only `memory.jsonl`（全量保留）+ `state.json`（原子写）；近**可配阈值**时选择性压缩（摘要前缀 + 最近后缀）；简历存源文件索引 + 首读摘要；热/冷分层缓存。

## Capabilities

### New Capabilities
- `skill-system`: 官方 SKILL.md 技能 + `SkillRegistry` + 确定性 stage→skill 加载 + per-skill allowed-tools + 共享 reference 注入 + LLM 工具使用循环
- `session-runtime`: 单 Agent 事件驱动入口 + `SessionManager`（按会话串行锁 / 跨会话并行 / 隔离）+ 一候选人一会话 + 事件类型分发
- `session-memory`: file-backed 会话存储（`state.json` + append-only `memory.jsonl`）+ 全量保留 + 阈值选择性压缩 + 简历索引摘要 + 热/冷分层 + 跨重启持久
- `stage-machine`: 4 宏阶段 + `finish(outcome)` 结构化迁移 + 护栏校验 + 人工闸（事件授予 send 工具）

### Modified Capabilities
- `web-test-console`: 控制台改为驱动单 Agent / 技能——事件触发（消息 / 面试完成 / HR 决策）、会话视图、skill 执行 Trace、HR 决策门

> 取代说明（归档时处理）：v2 的 `scene-workflows`、`interview-scoring-agent` 被 `skill-system` + `session-runtime` 取代；`candidate-store` 演进为 `session-memory`；`pipeline-rules` 演进为 `stage-machine`。

## Impact

- 新增: `src/skills/{communicate,screen,interview,decide}/SKILL.md` + `src/skills/_shared/references/faq.md`；`src/skills/loader.py`（SkillRegistry + 加载 + allowed-tools 限定 + ref 注入）；`src/runtime/session_manager.py`（按会话锁 + 事件入口）；`src/runtime/session_store.py`（file-backed：state.json + memory.jsonl + 压缩）；`src/runtime/agent_loop.py`（LLM 工具循环）
- 修改: `src/graph/state.py`（`SessionState`）；`src/pipeline/rules.py`（迁移护栏）；`src/web/server.py`（事件 doors + 会话视图 API）；`src/web/static/index.html`（单 Agent 控制台）
- 移除: `src/graph/nodes/scene_router.py`、`config/route_matrix.yaml`、`config/response_templates.yaml`、`SceneType`；双图（`interview_graph` 折回 interview skill）；v2 部分 workflow/score 节点
- 约束: 不引入新 pip 依赖（复用 openai function-calling / PyYAML / FastAPI）；LLM provider 需支持工具调用（DeepSeek 兼容）；**上下文阈值做成 settings 可配项、数字待核实 DeepSeek 窗口**；MVP 单进程（多进程并发留接口：锁→文件锁/DB，store→DB）；offer/拒信人工；真实 BOSS API 仍 Mock
