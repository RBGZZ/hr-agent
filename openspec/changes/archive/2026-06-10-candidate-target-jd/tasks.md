## 1. 数据准备

- [ ] 1.1 在 `resumes.yaml` 中为每个简历添加 `target_jd` 字段（根据技能匹配）
- [ ] 1.2 在 `CandidateStore` 新增 `get_target_jd(cid)` 方法

## 2. JD 加载与持久化

- [ ] 2.1 handler 首次加载 JD 到 `state.profile.jd`
- [ ] 2.2 agent.py ctx 新增 `jd_info`

## 3. screen 技能更新

- [ ] 3.1 screen SKILL.md 的 match_jd 步骤改为从上下文 jd_info.id 获取 jd_id

## 4. 验证

- [ ] 4.1 全量测试通过
- [ ] 4.2 手动测试：选 resume_01（Java岗）→ 验证 match_jd 使用 jd_01
