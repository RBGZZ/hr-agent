## Why

DeepSeek 在 `tool_choice="auto"` 下频繁跳过工具调用直接 `finish()`，screen/pre_interview/interview 三阶段空转到底——无对话、无评分、无通知。单靠技能提示词无法强制 LLM 调用工具，需要程序层面的必调工具校验。

## What Changes

- **BREAKING** `SKILL.md` YAML frontmatter 新增可选字段 `required-tools`：声明该阶段推进前必须调用的工具及最低次数（格式 `tool_name` 或 `tool_name:N`）
- `agent_loop.py` 在 LLM 调用 `finish` 前校验：若 `required-tools` 中任何工具未达最低调用次数，拒绝 finish 并注入错误消息引导 LLM 回去调用
- 四个技能分别声明必调工具

## Capabilities

### New Capabilities
- `required-tools-validation`: finish 前校验必调工具满足次数，未达标则拒绝并自动引导 LLM 重试

### Modified Capabilities
- `skill-system`: Skill dataclass 新增 `required_tools` 字段；技能 YAML 格式新增 `required-tools` 属性

## Impact

- `src/skills/loader.py` — Skill dataclass + parse_skill
- `src/skills/screen/SKILL.md` — 新增 `required-tools: [get_candidate_resume, match_jd]`
- `src/skills/pre_interview/SKILL.md` — 新增 `required-tools: [schedule_interview]`
- `src/skills/interview/SKILL.md` — 新增 `required-tools: [get_candidate_resume, send_message:3, save_score]`
- `src/runtime/agent_loop.py` — finish 分支加 required-tools 校验

各阶段 required-tools：
- screen: `get_candidate_resume, match_jd`
- pre_interview: `schedule_interview`
- interview: `get_candidate_resume, send_message:3, save_score`
- decide: 无
