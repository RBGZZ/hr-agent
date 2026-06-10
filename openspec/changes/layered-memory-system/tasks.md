## 1. SessionState 扩展 + SessionStore 增强

- [ ] 1.1 SessionState 新增 `conversation: list[dict]` 和 `profile: dict` 字段
- [ ] 1.2 SessionStore 新增 `load_profile(cid)` 和 `save_profile(cid, profile)` 方法（读写 profile.json）
- [ ] 1.3 SessionStore.load_state() 自动加载 memory.jsonl 到 state.conversation
- [ ] 1.4 更新相关测试

## 2. 对话持久化 — memory.jsonl 激活

- [ ] 2.1 handler 每轮 turn 后追加候选人和 Agent 消息到 state.conversation + memory.jsonl
- [ ] 2.2 每条记录含 role / content / stage / ts
- [ ] 2.3 send_message 工具不再写 CandidateStore（只返回状态）
- [ ] 2.4 `GET /api/candidates/{cid}/conversation` 改为从 SessionStore 读取

## 3. 候选人档案 — profile.json

- [ ] 3.1 agent.py turn 开始时加载 state.profile（从 profile.json）
- [ ] 3.2 agent.py 检查 profile.resume_summary 为空且有简历时，调 LLM 生成摘要
- [ ] 3.3 摘要写入 state.profile + 持久化到 profile.json
- [ ] 3.4 agent.py ctx 改为注入 state.profile（而非调 CandidateStore API）

## 4. agent.py 上下文重构

- [ ] 4.1 ctx["conversation"] 改为从 state.conversation 读取（按阶段组织）
- [ ] 4.2 ctx["candidate_info"] 改为从 state.profile + CandidateStore 混合读取
- [ ] 4.3 移除 agent.py 中对 CandidateStore.get_conversation() 的调用

## 5. CandidateStore 清理

- [ ] 5.1 移除 _conversations 字典及相关方法
- [ ] 5.2 send_message 工具简化：只返回成功状态，由 handler 负责持久化

## 6. 全量验证

- [ ] 6.1 全量测试 `pytest -m "not slow and not requires_api_key"` 确认全部通过
- [ ] 6.2 清理 sessions，重启服务器，手动测试对话持久化恢复
