## Context

当前 v3 招聘流水线有 4 个宏阶段，每次事件触发一个 turn，阶段通过 `finish(outcome)` 推进。系统基于 DeepSeek function-calling 实现 LLM tool-use 循环。本次重构合并 communicate+screen，新增 pre_interview 缓冲阶段，并将 interview 改为 Agent 自主面试。

## Goals / Non-Goals

**Goals:**
- 合并 communicate 和 screen 为单一阶段，减少手动触发
- 新增 pre_interview 阶段处理面试前的时间协调
- interview 阶段支持 Agent 主动面试（回顾简历→出题→评分→通知）
- 评分结果写入 SessionState.scores 并持久化
- 移除 guard 函数（简历检查由 screen 技能内部处理）

**Non-Goals:**
- 不接入真实日历系统（pre_interview 用 LLM 建议时间）
- 不实现多轮面试（技术面/HR 面拆分后续再做）
- 不修改 decide 阶段和人工闸逻辑

## Decisions

### 1. 阶段机重构

STAGES 从 `["communicate", "screen", "interview", "decide"]` 改为 `["screen", "pre_interview", "interview", "decide"]`。

_ADVANCE 映射：
- screen(pass) → pre_interview
- pre_interview(advance) → interview
- interview(pass) → decide
- fail 统一跳 decide（与现有逻辑一致）

guard 函数彻底移除——原先的唯一 guard（communicate→screen 需简历）不再适用，因为 screen 自己通过 `get_candidate_resume` 工具检查简历。

**替代方案**：保留 guard 为空函数。**选择移除**：空壳函数误导性大于价值。

### 2. 技能重组

| 技能 | 变更 | allowed-tools |
|------|------|---------------|
| communicate | **删除** | — |
| screen | 合并 communicate 职责 | send_message, get_candidate_resume, match_jd |
| pre_interview | **新建** | send_message, schedule_interview, get_conversation_history |
| interview | 改为 Agent 自主面试 | send_message, get_candidate_resume, save_score |
| decide | 不变 | []（默认） |

interview 移除 `get_interview_feedback`——面试由 Agent 自己做，不需要外部提交记录。移除 `schedule_interview`——约面已前移到 pre_interview。

### 3. pre_interview 流程

Agent 主动推进，不等待候选人发起：
1. 进入阶段后立即 `send_message` 通知候选人通过筛选，建议默认面试时间（LLM 基于当前日期+1天生成）
2. 调用 `schedule_interview` 预占时段
3. 根据候选人反馈调整或确认
4. 确认后 `finish(advance)` → interview
5. 失联/放弃 → `finish(fail)` → decide

**替代方案**：等待候选人先发消息。**选择主动推进**：与用户需求一致，且 pre_interview 的上游（screen）已经通知过候选人，这里应趁热打铁。

### 4. interview Agent 自主面试

进入 interview 后 Agent 主动发起：
1. `send_message` "准备开始面试，请确认"
2. `get_candidate_resume` 回顾简历背景
3. LLM 基于简历生成 3-5 个针对性问题，与候选人进行多轮问答
4. LLM 自行判断面试结束条件（信息足够/候选人回答质量下降）
5. `save_score` 保存评分
6. `send_message` 通知候选人结果
7. `finish(pass/fail)` → decide

评分由 LLM 根据对话内容评定（技术深度、沟通表达、匹配度等维度），非规则计算。

### 5. 评分持久化

`save_score` 工具将评分写入 `CandidateStore._scores[cid]`。每次 turn 完成后，`server.py` handler 调用 `CandidateStore.get_scores(cid)` 同步到 `SessionState.scores`，随 `state.json` 原子写入持久化。decide 阶段从 `state.scores` 读取全程评分数据。

**替代方案**：在 agent.py 的 turn 方法内同步。**选择在 server.py handler 同步**：保持 agent.py 纯净（不依赖 CandidateStore 的双向写入），handler 已有 store 访问权限。

## Risks / Trade-offs

- [LLM 自主面试质量不稳定] → interview 技能提示词需精心设计，包含评分维度和结束条件。后续可加 LLM Judge 交叉验证。
- [pre_interview 时间生成粗糙] → 当前用 LLM 生成建议时间（当前日期+1天），无真实日历。接口预留 `get_upcoming_interviews`，后续接入日历系统。
- [communicate 阶段删除导致旧 session 不兼容] → 默认阶段改为 screen，新候选人从 screen 开始。残留的 communicate 状态 session 可手动清理（`rm -rf sessions/`），开发阶段无生产数据。
- [auto-chain 可能过度推进] → `_run_turn` 已限制最多 4 轮且遇到 decide 停止。screen→pre_interview→interview 链式推进符合预期，每一阶段都会消费 LLM API 调用，开发阶段 DeepSeek API 费用可控。
