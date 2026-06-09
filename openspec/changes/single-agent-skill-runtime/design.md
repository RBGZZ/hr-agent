## Context

现状（已合并的 v2）：双图 `graph_app`(对话) + `interview_app`(面试评分) + `CandidateStore` 真相源 + `pipeline.next_stage` + REST doors。经 explore 决定回到单 Agent，用「阶段状态机 + 按阶段加载官方 SKILL.md 技能 + LLM 工具循环 + 事件驱动 + 文件持久会话」重写。约束：不引入新 pip 依赖、Mock-first、DeepSeek 工具调用、上下文阈值数字待核实。

## Goals / Non-Goals

**Goals:**
- 单 Agent：以当前阶段 SKILL.md 为系统提示、该阶段 allowed-tools 为工具的 LLM 工具循环。
- 官方 Anthropic SKILL.md 格式，**确定性 stage→skill 加载**（非 LLM 描述发现）。
- 阶段简化为 4 个宏阶段；事件驱动统一入口（含面试异步、未来自动面试）。
- 会话隔离 + 并发接口 + 跨重启持久 + 全量记忆 + 阈值选择性压缩。
- 人工闸结构化（offer/拒信）。

**Non-Goals:**
- 多进程真并行（留接口：锁→文件锁/DB，store→DB）。
- 真实 BOSS API（仍 Mock）；LLM 自主选 skill（用确定性 stage）；自动发 offer/拒信；阈值具体数字（可配待填）。

## Decisions

### D1: Runtime = LLM 工具使用 Agent（不再确定性图）
当前阶段 SKILL.md 作系统提示 + allowed-tools 子集，LLM 自主调工具至阶段目标达成。
- 理由：全流程自动化、未来自动面试自然。代价：更难测、需护栏（见 D6/D7）。

### D2: 官方 SKILL.md 格式 + 确定性 stage→skill 加载
采用官方文件格式（frontmatter `name`/`description`/`allowed-tools` + 正文）以求可移植；但选择由 `STAGE_SKILL_MAP[session.current_stage]` **确定性**加载，不靠 LLM 读 description 自主发现——招聘流程不该让模型自由判断身处哪个阶段。

### D3: scene 机制整体退役
意图判断被 agent loop 吸收；删除 `scene_router` / `route_matrix.yaml` / `response_templates.yaml` / `SceneType`，内容并入 SKILL.md 正文。

### D4: 阶段 8→4
`communicate` / `screen` / `interview` / `decide`；`eliminated` 为 decide 产出而非独立阶段；技术面/HR 面同一 interview skill、用 round 字段区分。

### D5: 事件驱动统一入口
`run(candidate_id, event)`，`event.type ∈ {candidate_msg, interview_completed, hr_decision}`。面试异步性 = "另一种事件进同一持久会话"，不需第二 Agent；未来自动面试复用 `interview_completed` 门。

### D6: 结构化迁移 + 护栏
每轮 skill 产出 `finish(outcome)`；`pipeline.next_stage(stage, outcome)` 后**护栏校验**（对照 store 现实，如 advance→screen 必须有简历），不合法则驳回、留原阶段。LLM 在 skill 内自主，skill 间迁移由结构 + 规则把关。

### D7: 人工闸 = 事件授予工具
`send_offer`/`send_rejection` 默认不在任何 skill 的 allowed-tools；仅当 `event.type=hr_decision` 时，loader 在该轮临时授予。Agent 平时物理发不出。

### D8: 记忆 = 追加日志 + 压缩视图
一会话一目录：`state.json`(原子写) + `memory.jsonl`(append-only 全量保留)。喂 LLM 的工作上下文 = 结构化事实 + `resume.summary` + 压缩摘要前缀 + 最近后缀；近**可配阈值**时增量选择性压缩（oldest-first，复用 `summarize_conversation`），**磁盘日志永不改写**。简历存源文件索引 + 首读摘要（按需可读原文）。热/冷分层缓存。

### D9: 并发 = 按会话串行锁
`SessionManager` 持 per-candidate `asyncio.Lock`，整轮 hold（load→run→save）；同会话串行、跨会话并行。隔离靠 candidate_id 分键 + 无全局可变态（除可换实现的 store）。多进程留文件锁/DB 口。

### D10: 横切 = 共享 references 注入
横切知识集中 `src/skills/_shared/references/`，loader 注入当前 skill 上下文，各 skill 只引用不重复（牺牲 skill 纯自包含换 DRY，因 app 是唯一消费者）。

## Risks / Trade-offs

- [Risk] LLM 自主 → 不确定/越界 → finish 结构化 + 迁移护栏 + 工具层断 send + allowed-tools 限权 四重约束。
- [Risk] 阈值 > 模型真实窗口会请求失败 → 阈值 settings 可配 + 待核实 DeepSeek 窗口 + tiktoken 仅估算需留余量。
- [Trade-off] append-only 与"压缩"看似矛盾 → 日志不改写，压缩只改"喂给视图"（摘要前缀 + 最近后缀），全量仍在盘上。
- [Risk] 测试形态变化 → 从"节点断言"转向：护栏/迁移单测 + 工具授予门单测 + skill 行为/eval；需设计**可脚本化的 mock 工具调用 provider** 保持确定性。
- [Risk] 大重写覆盖 v2 → 分阶段迁移（先 runtime/store，再 loop/skills，后 console），每阶段保持可测。

## Migration Plan

1. **会话/记忆层**：`SessionStore`（目录 + jsonl + state 原子写 + 压缩）+ `SessionManager`（按会话锁 + 事件入口），暂不接 LLM 循环，单测。
2. **Agent loop**：LLM 工具循环 + `SkillRegistry` + loader（allowed-tools 限定 / ref 注入）；mock 工具调用 provider。
3. **4 个 SKILL.md**（用 writing-skills 方法论）+ `STAGE_SKILL_MAP` + `finish`/护栏迁移。
4. **事件 doors** + 人工闸事件授予 + 收编 interview 评分为 interview skill。
5. **退役 scene 机制** + 折回双图；console 改单 Agent（事件触发/会话视图/skill Trace/HR 决策门）。
6. **e2e 全流程**（沟通→筛选→面试→决策）+ 并发隔离测试。

## Open Questions

- 上下文阈值数字：待核实 DeepSeek 当前模型窗口后填（先做 settings 可配项）。
- mock provider 如何模拟"工具调用循环"以保持测试确定性（需一个可脚本化的 mock tool-use 实现）。
- SKILL.md 正文里"阶段目标达成"的判定要写多细，才能让 LLM 稳定地 `finish` 出正确 outcome。
