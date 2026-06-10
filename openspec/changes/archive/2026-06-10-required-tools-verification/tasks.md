## 1. Skill 格式扩展

- [ ] 1.1 修改 `src/skills/loader.py`：`Skill` dataclass 新增 `required_tools: dict`，`parse_skill()` 从 YAML 解析 `required-tools` 字段并归一化为 `{name: count}` 格式
- [ ] 1.2 更新 SKILL.md 文件：screen、pre_interview、interview 的 frontmatter 各加 `required-tools`
- [ ] 1.3 运行 `pytest tests/test_skill_loader.py -v` 确认解析正确

## 2. agent_loop 校验逻辑

- [ ] 2.1 修改 `src/runtime/agent_loop.py`：`run_skill()` 接收 `required_tools` 参数；在 finish 分支（outcome ≠ "stay"）校验调用次数；未达标注入错误消息并 continue
- [ ] 2.2 修改 `src/runtime/agent.py`：`Agent.turn()` 将 `skill.required_tools` 传给 `run_skill()`
- [ ] 2.3 运行 `pytest tests/test_agent_loop.py -v` 确认校验逻辑正确

## 3. 全量验证

- [ ] 3.1 运行 `pytest -m "not slow and not requires_api_key"` 确认全量通过
- [ ] 3.2 清理 session，重启服务器，手动测试流水线确认工具被强制调用
