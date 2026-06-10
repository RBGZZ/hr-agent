# web-test-console Delta Specification

## MODIFIED Requirements

### Requirement: 会话视图

控制台 SHALL 展示当前会话状态：`current_stage`、`pending`、记忆摘要、已有评分。阶段标签 SHALL 为：screen=筛选、pre_interview=待面试、interview=面试、decide=终局。数据源为 `GET /api/candidates/{cid}/session`。默认阶段 SHALL 为 screen。

#### Scenario: 查看新候选人的会话
- **WHEN** 选中一个未交互过的新候选人
- **THEN** 控制台 SHALL 显示其阶段为"筛选"而非"沟通"

### Requirement: 技能执行 Trace

控制台 Trace 面板 SHALL 以 turn card 形式展示每轮执行的：当前 stage badge、激活的技能名、工具调用序列与 `finish` outcome。stage badge 的 CSS 类 SHALL 包含新阶段 `pre_interview` 的样式。

#### Scenario: pre_interview 轮 Trace
- **WHEN** 处理 `pre_interview` 阶段的一轮
- **THEN** Trace SHALL 显示 `stage=pre_interview`、`skill=pre_interview`、工具序列与 outcome

### Requirement: Test Bank 显示阶段与评分

候选人列表 SHALL 按更新后的阶段标签（筛选/待面试/面试/终局）显示每位候选人的当前 stage 与评分徽章。

#### Scenario: 候选人列表带新阶段徽章
- **WHEN** 加载候选人列表
- **THEN** 每行 SHALL 显示更新后的阶段标签及已有评分
- **AND** "沟通"标签 SHALL 不再出现
