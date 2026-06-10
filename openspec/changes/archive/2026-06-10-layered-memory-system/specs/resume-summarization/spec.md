# resume-summarization Specification

## Purpose
首次获取简历后 LLM 自动生成摘要存入 profile.json，后续不再重复调用。

## ADDED Requirements

### Requirement: 简历摘要自动生成

当 `get_candidate_resume` 工具被首次调用且 `state.profile.resume_summary` 为空时，系统 SHALL 调用 LLM 生成简历摘要并写入 `state.profile.resume_summary` 和 profile.json。

#### Scenario: 首次获取简历
- **WHEN** Agent 调用 `get_candidate_resume` 成功返回完整简历
- **AND** `state.profile.resume_summary` 为空
- **THEN** 系统 SHALL 调用 LLM 生成不超过 300 字的简历摘要
- **AND** SHALL 写入 state.profile.resume_summary
- **AND** SHALL 持久化到 profile.json

#### Scenario: 已存在摘要
- **WHEN** Agent 再次调用 `get_candidate_resume`
- **AND** `state.profile.resume_summary` 已有值
- **THEN** 系统 SHALL NOT 再次调用 LLM
- **AND** 直接返回已有摘要

### Requirement: 简历原文按需获取

简历摘要 SHALL 注入 LLM 上下文供日常参考。若需全文细节，Agent SHALL 通过 `get_candidate_resume` 工具获取完整简历数据。

#### Scenario: 摘要注入上下文
- **WHEN** agent.py 构建 LLM 上下文
- **THEN** ctx SHALL 包含 `profile.resume_summary`
- **AND** 不包含完整简历原文（大 token）
