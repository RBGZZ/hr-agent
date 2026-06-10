## 1. 阶段机重构

- [ ] 1.1 修改 `src/pipeline/stage_machine.py`：STAGES 改为 `["screen", "pre_interview", "interview", "decide"]`，_ADVANCE 更新映射，移除 guard 函数
- [ ] 1.2 修改 `src/runtime/agent.py`：移除 guard 调用，保留阶段推进逻辑
- [ ] 1.3 修改 `src/runtime/session_store.py`：DEFAULT_STAGE 从 `"communicate"` 改为 `"screen"`
- [ ] 1.4 更新 `tests/test_stage_machine_v3.py`：STAGES 断言、advance 测试、移除 guard 测试

## 2. 技能重组

- [ ] 2.1 修改 `src/skills/loader.py`：STAGE_SKILL_MAP 移除 communicate，新增 pre_interview
- [ ] 2.2 删除 `src/skills/communicate/` 整个目录
- [ ] 2.3 重写 `src/skills/screen/SKILL.md`：合并 communicate 职责（打招呼/FAQ/索要简历 + JD匹配/评分/通知），allowed-tools: [send_message, get_candidate_resume, match_jd]
- [ ] 2.4 新建 `src/skills/pre_interview/` 目录和 SKILL.md：主动通知→建议时间→schedule_interview→协调→advance/fail，allowed-tools: [send_message, schedule_interview, get_conversation_history]
- [ ] 2.5 重写 `src/skills/interview/SKILL.md`：Agent 自主面试（确认→回顾简历→出题→多轮问答→save_score→通知→pass/fail），allowed-tools: [send_message, get_candidate_resume, save_score]
- [ ] 2.6 更新 `tests/test_skill_loader.py`：移除 communicate 断言，新增 pre_interview，更新 screen/interview 的 allowed_tools

## 3. 评分持久化

- [ ] 3.1 修改 `src/tools/resume.py`：`save_score` 工具改为实际写入 CandidateStore
- [ ] 3.2 修改 `src/web/server.py`：handler 闭包在 turn 完成后同步 CandidateStore.get_scores(cid) → state.scores
- [ ] 3.3 验证 `src/runtime/session_store.py`：state.json 已含 scores 字段持久化（确认无需改动）

## 4. Web 控制台更新

- [ ] 4.1 修改 `src/web/static/index.html`：STAGE_CN 更新标签（screen:"筛选", pre_interview:"待面试", interview:"面试", decide:"终局"），移除 "沟通"
- [ ] 4.2 新增 `.stg-pre_interview` CSS 类
- [ ] 4.3 更新 `src/web/server.py`：面试完成端点阶段校验适配新阶段名（如有）

## 5. 事件链式推进适配

- [ ] 5.1 确认 `server.py:_run_turn` 的 auto-chain 逻辑在新阶段序列下正确工作（screen→pre_interview→interview→decide）
- [ ] 5.2 确认 `server.py:_run_turn` 的合并 tool_calls 逻辑在各阶段均正常

## 6. E2E 和集成测试更新

- [ ] 6.1 更新 `tests/test_e2e_v3.py`：阶段名从 communicate 改为 screen，覆盖 pre_interview 链
- [ ] 6.2 更新 `tests/test_events_human_gate.py`：communicate 测试改为 screen
- [ ] 6.3 更新 `tests/test_web_v3.py`：默认阶段断言从 communicate 改为 screen，interview-complete 阶段校验适配
- [ ] 6.4 更新 `tests/test_session_manager.py`：默认阶段引用
- [ ] 6.5 更新 `tests/test_session_store.py`：默认阶段引用
- [ ] 6.6 更新 `tests/test_logging.py`：communicate 引用

## 7. 清理与验证

- [ ] 7.1 清理所有 session 数据：`rm -rf D:/CC/sessions/*`
- [ ] 7.2 运行全量快速测试：`pytest -m "not slow and not requires_api_key"` 确认全部通过
- [ ] 7.3 启动 Web 服务器，手动测试完整流水线：发简历→筛选→待面试→面试→终局
