## Why

当前单一 Agent 把"实时招聘对话"和"面试后评分"挤在同一张 LangGraph 图里，但两者运行特征截然不同：前者同步、逐条消息驱动；后者异步、由"面试完成"触发，且评分目标是将来对接**真人面试**。混在一张图里会让对话流程被面试节点拖累、评分逻辑无法独立触发与测试。更关键的是，候选人流程状态（stage）目前只活在 LangGraph checkpointer 里、从未落到共享数据源——一旦拆成两个 Agent，状态根本无法共享。

## What Changes

- **拆分为两个 Agent / 两张图**（同一 FastAPI 进程，各自入口）：
  - **对话交流 Agent**：实时与候选人对话、收简历、简历评分、约面试/约下一轮。**BREAKING**: 从对话图移除 `interview_sim_workflow` / `interview_feedback_workflow` / `interview_score` 三个节点及 SceneRouter 中 tech/hr 阶段的强制 sim 路由。
  - **面试评分 Agent**：独立编译的纯评分图，消费 `InterviewRecord`（type / 转写 / 反馈 / 评分）产出多维评分 + verdict + 报告，写回 store。
- **`interview_sim` 降级为 dev 期"面试来源"**：生产由真人面试官提交反馈产出同一种 `InterviewRecord`；sim 仅用于开发期造数据。
- **CandidateStore 升级为唯一真相源**（接口化，未来可换 DB），持有 stage / scores / InterviewRecord / report。**BREAKING**: 修复"阶段迁移只写 AgentState、未持久化到 store"的现状——所有 stage 变更改为写回 store，entry 一律以 store 为准读取。
- **新增流程迁移规则**：`(stage, verdict) → next_stage` 纯函数；终局动作（发 offer / 拒信）改为**人工决策闸**，Agent 只产出建议、不自动发送。中间推进（tech 过 → 约 HR 轮）保持自动。
- **拉模式闭环**：评分 Agent 只写 store、不主动推送；对话 Agent 在 HR 下次交互时读 store 决定动作，终局阶段向 HR 呈现评分+建议。
- **Web 测试控制台升级**：动态 Trace（按 `run_start.nodes` 渲染当前 Agent 的图，不再 hardcode 节点）、面试操作区（生成模拟面试 → 查看 Record → 评分）、评分卡 + 报告渲染、Test Bank 显示 stage/分数徽章、HR 终局复核面板。

## Capabilities

### New Capabilities
- `interview-scoring-agent`: 独立的纯评分图——消费 InterviewRecord，产出多维评分 / verdict / 报告，由记录提交触发，拉模式写回 store。
- `candidate-store`: CandidateStore 升级为 stage / scores / InterviewRecord / report 的唯一真相源（接口化），补齐 stage 写回与面试记录读写。
- `pipeline-rules`: 阶段迁移纯函数 `(stage, verdict) → next_stage` + 终局人工决策闸（offer / 拒信不自动发送）。

### Modified Capabilities
- `scene-workflows`: 对话图移除面试主持 / 反馈 / 评分节点，改为独立编译的对话图；终局阶段产出面向 HR 的建议而非候选人消息。
- `web-test-console`: 三栏控制台升级为驱动两个 Agent（动态节点条）、面试操作区、评分卡、HR 终局复核。

## Impact

- 新增: `src/graph/interview_graph.py`（评分图编译）、`src/graph/nodes/interview/`（ingest_record / interview_score / report 节点）、`src/pipeline/rules.py`（迁移规则纯函数）
- 修改: `src/tools/datastore.py` —— 新增 InterviewRecord 存储 + stage/scores/report 读写（抽 `Store` 接口，内存实现保留，预留 DB 实现位）
- 修改: `src/graph/graph.py`（拆出 `conversation_graph`，移除面试节点与边）、`src/graph/nodes/scene_router.py`（移除 tech/hr 强制 sim 路由）、`src/graph/nodes/entry.py`（以 store 为准读 stage）、`src/graph/nodes/scores/*`（写回 store）
- 迁移: `interview_sim_workflow.py` → dev 期面试来源；`interview_score.py` → 评分图节点
- 修改: `src/web/server.py`（新增 `POST /api/interviews/{id}/score`、`POST /api/candidates/{cid}/mock-interview`，及 store stage/record 读写 API）、`src/web/static/index.html`（动态 Trace + 面试操作区 + 评分卡 + HR 复核）
- 约束: 不引入新 pip 依赖（复用 openai / PyYAML / FastAPI）；仍 Mock-first；单 HR；不做真实 BOSS API 对接
