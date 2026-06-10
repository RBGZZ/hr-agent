# skill-system Delta Specification

## MODIFIED Requirements

### Requirement: screen 技能动态 JD

screen 技能调用 `match_jd` 时，jd_id SHALL 从上下文的 `jd_info.id` 获取，SHALL NOT 硬编码为固定值。

#### Scenario: 动态 JD 匹配
- **WHEN** screen 技能的 match_jd 步骤被触发
- **THEN** jd_id SHALL 取自 `profile.jd.id`
- **AND** 不同候选人 SHALL 匹配各自的目标岗位
