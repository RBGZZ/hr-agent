# Snapshot Testing

## ADDED Requirements

### Requirement: 快照保存

系统 SHALL 提供 `--save-snapshots` CLI 标志，首次运行时将每个测试用例的 LLM 输出保存为 JSON 快照文件。快照文件按测试分组分目录存放在 `tests/test_data/snapshots/<method>/<test_id>.json`。

#### Scenario: 首次保存快照
- **WHEN** 以 `--save-snapshots` 标志运行真机测试
- **THEN** snapshots/ 目录下 SHALL 生成与测试用例 id 对应的 JSON 文件，内容包含 output、timestamp、model、input_hash

#### Scenario: 快照内容包含元数据
- **WHEN** 打开任意快照 JSON
- **THEN** SHALL 包含 output、timestamp、model、input_hash、test_id 字段

### Requirement: 快照对比

系统 SHALL 在后续运行时自动加载已存在的快照并与新输出对比。结构一致（JSON 字段相同）视为匹配；结构变化更新快照中的 timestamp 并标记 `snapshot_changed: true`。对比结果记录在 test result summary 中。

#### Scenario: 输出一致
- **WHEN** 新输出 scene_type 和旧快照相同
- **THEN** 测试 SHALL pass，不更新快照文件

#### Scenario: 输出结构变化
- **WHEN** 新输出缺少旧快照中的字段或值类型改变
- **THEN** 测试 SHALL 标记为 xfail（预期变化），并输出 diff 摘要

### Requirement: 快照更新

系统 SHALL 提供 `--update-snapshots` CLI 标志，强制用当前输出覆盖所有已有快照文件。用于模型升级后批量更新基线。

#### Scenario: 模型升级后更新
- **WHEN** 以 `--update-snapshots` 标志运行
- **THEN** 所有已有快照文件 SHALL 被当前输出覆盖，model 字段更新为新模型名

### Requirement: 快照版本管理

快照文件 SHALL 纳入 git 版本管理。PR 中的快照变更 SHALL 在 diff 中可见。

#### Scenario: 快照纳入 git
- **WHEN** 提交包含快照变更的 commit
- **THEN** 新增/修改的 JSON 文件 SHALL 出现在 git diff 中，reviewer 可查看模型行为变化

### Requirement: 快照与 Judge 集成

系统 SHALL 在快照中记录 Judge 评估结果。当快照对比发现变化时，自动触发 Judge 重新评估新输出。

#### Scenario: 快照变化触发 Judge
- **WHEN** 快照对比发现输出变化
- **THEN** Judge SHALL 自动评估新输出，裁决结果 SHALL 写入更新后的快照
