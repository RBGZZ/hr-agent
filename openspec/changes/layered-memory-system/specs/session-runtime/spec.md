# session-runtime Delta Specification

## MODIFIED Requirements

### Requirement: SessionState 数据结构

SessionState SHALL 新增 `conversation: list[dict]`（对话内存缓存）和 `profile: dict`（候选人档案）字段。`conversation` SHALL 在会话启动时从 memory.jsonl 全量加载，运行时追加。`profile` SHALL 从 profile.json 加载。

#### Scenario: 新会话默认值
- **WHEN** 创建新的 SessionState
- **THEN** conversation SHALL 为空列表
- **AND** profile SHALL 为空字典

### Requirement: 会话启动加载

SessionManager 或 Agent 在会话启动时 SHALL 检查文件是否存在并加载：
1. state.json → SessionState 各字段
2. profile.json → SessionState.profile
3. memory.jsonl → SessionState.conversation（全量）

文件不存在 SHALL 使用默认值。

#### Scenario: 首次访问
- **WHEN** 候选人无任何会话文件
- **THEN** SHALL 创建默认 state、空 profile、空 conversation
