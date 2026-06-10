## Context

当前有 SessionStore（文件持久化）和 CandidateStore（内存 Mock 数据）两套存储。对话历史散落在 CandidateStore 中，重启丢失。SessionStore 的 memory.jsonl 和 memory.py 的 compaction 逻辑已存在但从未接入。

## Goals

- 对话持久化到 memory.jsonl，启动时加载到内存，运行时追加
- 候选人档案（name, skills, resume_summary）独立存储到 profile.json
- 简历内容由 LLM 摘要后存入 profile.json，原文通过工具按需获取
- 移除 CandidateStore 的对话存储

## Non-Goals

- 不接入外部向量数据库
- 不实现跨候选人知识库（长期记忆）

## Decisions

### 1. 三层文件结构

```
sessions/<cid>/
├── state.json       L1: 会话状态 (stage, scores, pending, updated_at)
├── profile.json     L2: 候选人档案 (name, skills, resume_summary)
└── memory.jsonl     L3: 对话流水 (每行 JSON: role, content, stage, ts)
```

加载顺序：state.json → profile.json → memory.jsonl。文件不存在时创建空结构。

**替代方案**：全部写 state.json。**选择独立文件**：职责分离，state.json 保持轻量（原子写入），memory.jsonl 追加写入不影响 state 文件。

### 2. 对话写入时机

handler 在每轮 turn 完成后统一写入。消息来源：

- 候选人消息：从 `event.payload.text` 提取
- Agent 消息：从 `send_message` 工具的 `arguments.content` 提取（遍历 `result.tool_calls`）
- stage：从 `state.current_stage` 取（写入时是 turn 开始时的阶段）

### 3. 简历摘要

agent.py 在 turn 开始时检查 `state.profile.resume_summary`。若为空且 CandidateStore 中有简历，调用 LLM `summarize_conversation`（或 `chat`）生成摘要，写入 `state.profile` 并持久化到 profile.json。后续 turn 直接读取，不重复调 LLM。

### 4. CandidateStore 职责简化

```
移出: _conversations, send_message(), get_conversation(), record_outbound()
保留: _candidates (简历), _jds (JD), _scores (评分), _records (面试记录), _stages
```

`send_message` 工具改为只返回状态，不写 CandidateStore。handler 统一负责对话持久化。

### 5. SessionState 新增字段

```python
conversation: list[dict] = field(default_factory=list)  # memory.jsonl 的完整加载
profile: dict = field(default_factory=dict)              # profile.json 的内容
```

写入时：追加到 conversation 列表 + 同时追加 memory.jsonl（双重保障）。
读取时：agent.py 从 state.conversation 取最近 N 条，按阶段组织为上下文文本。
