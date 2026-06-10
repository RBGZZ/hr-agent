# session-memory Specification

## Purpose
Per-candidate file-backed session persistence with append-only memory, atomic state writes, selective compression for LLM context windows, resume index caching, and hot/cold tiering.

## Requirements
### Requirement: file-backed 跨重启持久

每个会话 SHALL 持久化为 `sessions/<candidate_id>/` 目录，含 `state.json`（阶段/评分/记录/简历索引摘要/pending）与 `memory.jsonl`（对话日志）。进程重启后 SHALL 能按 candidate_id 恢复会话。

#### Scenario: 重启恢复
- **WHEN** 进程重启后以已存在的 candidate_id 访问会话
- **THEN** SHALL 从文件恢复其 `current_stage` 与历史记忆

### Requirement: append-only 全量记忆

每轮对话 SHALL 以追加方式写入 `memory.jsonl`，SHALL NOT 改写或删除既有行；磁盘上 SHALL 保留全量历史。

#### Scenario: 日志只增
- **WHEN** 一个会话经历多轮对话
- **THEN** `memory.jsonl` SHALL 含所有历史行且顺序不变

### Requirement: 原子状态写

`state.json` 的写入 SHALL 通过临时文件 + 原子替换（`os.replace`）完成，以防崩溃中途写坏。

#### Scenario: 写入原子
- **WHEN** 写 `state.json` 过程中进程崩溃
- **THEN** 磁盘上的 `state.json` SHALL 要么是旧完整版、要么是新完整版，不出现半截文件

### Requirement: 阈值选择性压缩（仅作用于喂给视图）

喂给 LLM 的工作上下文 SHALL 由结构化事实 + `resume.summary` + 压缩摘要前缀 + 最近原文后缀组成。当估算 token 接近**可配阈值**时，系统 SHALL 增量地将最老段（oldest-first，已完成阶段优先）并入摘要前缀，而 SHALL NOT 改写磁盘上的 `memory.jsonl`。

#### Scenario: 近阈值压缩
- **WHEN** 拼装的工作上下文估算 token 接近阈值
- **THEN** 最老阶段的原文 SHALL 被其摘要替换进喂给视图，最近原文 SHALL 保留
- **AND** 磁盘 `memory.jsonl` SHALL 仍为全量、未被改写

#### Scenario: 阈值可配
- **WHEN** 在 settings 中调整上下文阈值
- **THEN** 压缩触发点 SHALL 随之改变

### Requirement: 简历索引 + 首读摘要

简历 SHALL 仅以源文件索引存储；首次读取时 SHALL 生成摘要存入 `state.json`，之后默认使用摘要而非重读原文（必要时可按索引再读原文）。

#### Scenario: 复用简历摘要
- **WHEN** 同一会话第二次需要简历信息
- **THEN** SHALL 使用已缓存的摘要，不重新读取/灌入原文

### Requirement: 热/冷分层

活跃会话 SHALL 在内存缓存（状态 + 摘要 + 最近窗口）；不活跃会话 SHALL 可被淘汰出内存而保留文件，并在下次访问时懒加载。

#### Scenario: 不活跃淘汰
- **WHEN** 一个会话长时间不活跃
- **THEN** 其可被移出内存缓存，文件仍在；再次访问时从文件懒加载
