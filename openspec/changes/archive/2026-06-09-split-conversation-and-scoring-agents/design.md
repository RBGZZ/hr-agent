## Context

当前是单一 LangGraph 图：`entry → scene_router → {message | resume_screen→resume_score | interview_invite | interview_feedback | interview_sim} → [interview_score] → response → end`。面试的"主持"(interview_sim，DeepSeek 面试官↔Qwen 候选人)、"反馈"、"评分"都内嵌在这张对话图里，由 `scene_router` 在 `stage ∈ {tech_interview, hr_interview}` 时强制路由到 sim。

经代码核查发现一个隐患：所有 stage 迁移（resume_score、interview_score、interview_invite）只写入 `AgentState["current_stage"]`，由 `MemorySaver` 按 `thread_id=candidate_X` 持久化；`CandidateStore._stages` 从未被图流程写入（只有未被调用的 `update_candidate_stage` 工具会写）。即**当前 stage 的真相源是 per-候选人的 checkpointer，不是共享 store**。单图时代无碍，拆成两个 Agent 后状态无法共享。

约束：不引入新 pip 依赖（复用 openai / PyYAML / FastAPI）；仍 Mock-first；单 HR；面试评分**将来要对接真人面试**。

## Goals / Non-Goals

**Goals:**
- 对话图与面试评分图**分离**：各自编译、各自入口、各自可独立测试。
- 面试评分 Agent **纯消费** `InterviewRecord`（进行≠评分），天然支持将来的真人面试。
- `CandidateStore` 升级为 stage / scores / InterviewRecord / report 的**唯一真相源**，并接口化。
- **拉模式**闭环 + 终局**人工决策闸**（offer / 拒信不自动发）。
- Web 测试控制台能驱动并可视化两个 Agent。

**Non-Goals:**
- 真实 BOSS 直聘 API 对接（仍 Mock）。
- 多 HR 并发、真正的数据库（接口预留，本期仍内存实现）。
- 消息队列（接口预留，本期 REST 同进程触发）。
- 自动发放 offer / 拒信（永远人工）。
- 推模式即时通知（β，留作演进，脚手架 `unprocessed_events`/`SYSTEM_EVENT` 已在）。

## Decisions

### D1: 双图同进程 + 双入口（不用子图，不用双服务）
两张独立编译的 `StateGraph`（`conversation_graph` / `interview_graph`），跑在同一 FastAPI 进程，各开各的门（对话走 WebSocket/CLI，评分走 REST 端点）。
- 理由：子图只是代码组织、给不了异步独立触发；双服务要求全状态外部化，现阶段 Mock+单 HR 过早。双图双门在不过度工程的前提下满足"面试完成后异步评分"。
- 替代：① 子图——动机落空；② 双服务——过早。

### D2: 状态归属——store 真相源，checkpointer 只管本图工作态
流程状态（stage / scores / InterviewRecord / report）落 `CandidateStore`；每张图的 MemorySaver 只存本图临时工作记忆。entry 一律以 store 为准读 stage；所有迁移写回 store。顺带修复 D-context 的隐患。
- 替代：两图共用一个 MemorySaver + 同 thread_id——checkpoint 按图形状存，会互相覆盖，脆弱，否决。

### D3: 评分 Agent 纯消费 InterviewRecord；sim 降为 dev 来源
"进行面试"与"评分"是两个工种，接缝是 `InterviewRecord`。评分图契约："给我一份记录，还你一份评分"。`interview_sim` 不再进任何主流程图，降级为开发期"造一份假记录"的来源；生产由真人面试官提交反馈产出同一种记录。
- 理由：用户明确"将来给真人面试打分"。纯消费让真人/模拟通吃、评分图可独立单测。
- 替代：评分 Agent 既主持又评分——把异步接缝吞掉，且与真人面试相悖。

### D4: 触发——记录提交即触发评分
"面试完成" = "InterviewRecord 被提交"。提交动作（dev：sim 生成；prod：面试官提交）直接拉起评分图。本期为进程内 REST 端点，结构预留队列消费者。
- 替代：定时轮询——多余。

### D5: 拉模式闭环（不推）
评分图只写 store、不主动喊对话 Agent。对话 Agent 在 HR/候选人下次交互时由 entry 读 store 决定动作。
- 理由：招聘是 HR 在环的真实产品；拉模式域最干净、复用现成 entry-读-store。
- 替代：推模式（写完投 `system_event` 立即跑对话图）——脚手架已在，留作"要即时通知"时的演进。

### D6: 终局人工决策闸
`offer` / 拒信由人工决定与发送；Agent 只产出评分+建议并呈现给 HR，绝不自动发候选人消息。中间推进（tech 过 → 约 HR 轮）保持自动。
- 理由：offer/拒信是高承诺敏感动作。

### D7: pipeline 迁移规则抽纯函数共享
`next_stage(stage, verdict)` 做成纯函数放共享模块，谁写 store 谁调，避免迁移逻辑散落两图。

### D8: Web 动态 Trace 复用 `run_start.nodes`
前端现在 hardcode 节点列表并丢弃后端发来的 `run_start.nodes`。改为按该事件动态建节点条，两张图的 Trace 自动适配，近零成本。

## Risks / Trade-offs

- [Risk] 内存 store 多进程时失效 → 接口化预留，B→C 时只换实现不动图。
- [Risk] store + 两 checkpointer = 多处状态，易再引入"stage 重复"隐患 → 纪律固化：流程态只认 store，checkpointer 不当权威；entry 永远从 store 读。
- [Risk] 拉模式下结果通知有延迟（等下次交互）→ HR 在环可接受；需即时再上推模式(β)。
- [Risk] `InterviewRecord` 要同时容纳真人结构化反馈与 sim 自由转写 → schema 设宽松，transcript / feedback / ratings 皆可选，至少其一存在。
- [Trade-off] 双图比单图多一套编译与入口 → 换来独立触发与独立可测。

## Migration Plan

1. **存储层先行（不改图行为）**：抽 `Store` 接口 + `InterviewRecord`，stage/scores/report 读写落 store，entry 改为以 store 为准，score 节点写回 store——独立验证修复"stage 不持久化"隐患。
2. **拆对话图**：从 `graph.py` 移除 interview_sim/feedback/score 节点与边及 scene_router 强制路由，得到 `conversation_graph`；`interview_sim_workflow` 迁为 dev 期面试来源。
3. **建评分图**：`interview_graph`（ingest_record → interview_score → report）+ `pipeline/rules.py` + REST 评分门 + dev 模拟面试端点。
4. **Web 升级**：动态 Trace、面试操作区、评分卡/报告、Test Bank stage/分徽章、HR 终局复核。
5. **测试**：对话图回归（移除节点后路由不破）+ 评分图独立单测（喂 record 断言评分）+ e2e 回环（约面试→生成记录→评分→stage 推进→HR 复核）。

## Resolved for MVP (全流程优先)

本期目标是打通端到端全流程，三个待定项一律取**最低可用**解：

- **终局失败态**：复用现有 `eliminated`，不新增 stage。`hr+pass → offer_pending`、`fail → eliminated`；"人工闸"纯靠行为保证（Agent 不自动发 offer/拒信，仅在 HR 复核面板呈现建议），stage 迁移与消息发送解耦。`pending_decision` 等更精确建模留作后续。
- **评分 rubric**：MVP 直接复用现有 `provider.score_candidate`，产出 `score` + 阈值判定的 `verdict` + 文字 `report`；逐维度打分（dimensions）尽力而为、可空。复用 `tests/judge/` 的多维 rubric 升级留作后续。
- **真人面试反馈入口**：本期只落地"dev sim 来源 + `InterviewRecord` 契约（含可空 `feedback` 字段）"；真人面试官的提交 UI/端点不在本期，接口已为其留位。
