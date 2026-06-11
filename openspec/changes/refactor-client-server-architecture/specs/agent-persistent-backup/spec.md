# agent-persistent-backup Specification

## Purpose
Agent Client 从平台 Server 获取候选人数据后，在本地 `sessions/{cid}/backup/` 目录下持久化备份。平台是权威数据源，本地备份用于审计、恢复、调试和复盘。

## ADDED Requirements

### Requirement: 平台数据响应必须持久化备份

Agent SHALL 在平台数据类工具 HTTP 调用成功后，将 Server 返回的完整响应数据自动写入 `sessions/{cid}/backup/` 目录。备份操作 SHALL 对 LLM/Skill 透明，技能和 prompt 无需感知备份逻辑。

#### Scenario: 备份简历数据
- **WHEN** Agent 成功调用 get_candidate_resume 并收到响应
- **THEN** SHALL 将响应数据持久化写入 `sessions/{cid}/backup/resume.json`

#### Scenario: 备份候选人资料
- **WHEN** Agent 成功调用 get_candidate_state 并收到响应
- **THEN** SHALL 将响应数据持久化写入 `sessions/{cid}/backup/candidate_profile.json`

#### Scenario: 备份会话历史
- **WHEN** Agent 成功调用 get_conversation_history 并收到响应
- **THEN** SHALL 将响应数据持久化写入 `sessions/{cid}/backup/conversation_history.json`

#### Scenario: 备份匹配结果
- **WHEN** Agent 成功调用 match_jd 并收到响应
- **THEN** SHALL 将响应数据持久化写入 `sessions/{cid}/backup/match.json`

### Requirement: 备份文件格式

备份文件 SHALL 为 UTF-8 JSON，文件名 SHALL 映射平台数据工具名：`get_candidate_state` → `candidate_profile.json`、`get_candidate_resume` → `resume.json`、`get_conversation_history` → `conversation_history.json`、`match_jd` → `match.json`、`get_target_jd` → `jd.json`。每条备份 SHALL 包含 `backed_up_at` 时间戳和完整 `data` 字段。

#### Scenario: 备份文件结构
- **WHEN** 读取 `sessions/resume_01/backup/resume.json`
- **THEN** 文件 SHALL 包含 `{"backed_up_at": "2026-06-11T...", "data": {...}}`

### Requirement: 备份必须落盘

Agent Client SHALL 将备份写入磁盘，不得仅保存在内存中。写入 SHALL 使用临时文件加原子替换，避免进程中断导致半写入 JSON 文件。

#### Scenario: Agent 重启后备份仍存在
- **WHEN** Agent 成功拉取 resume_01 的简历后进程重启
- **THEN** `sessions/resume_01/backup/resume.json` SHALL 仍存在且可被 UTF-8 JSON 解析

### Requirement: 平台优先于本地备份

本地备份 SHALL NOT 作为权威数据源反向覆盖平台。Agent 正常推理时 SHALL 优先调用平台 API；本地备份仅用于审计、恢复、调试和复盘。若后续实现读取备份作为降级路径，必须在 trace 中标记数据来源为 `backup`。

#### Scenario: 正常拉取仍访问平台
- **WHEN** `sessions/{cid}/backup/resume.json` 已存在且 Agent 再次需要最新简历
- **THEN** Agent SHALL 调用平台 API 获取最新数据，并在成功后更新本地备份
