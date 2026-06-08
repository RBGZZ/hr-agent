、## Context

全新项目，从零构建招聘 Agent 系统。当前聚焦招聘全流程：职位发布、简历管理、面试安排、Offer 管理。通过 AI Agent 提供自然语言交互和主动推送能力。

约束：
- Python + FastAPI + React + PostgreSQL
- 国产大模型优先，保留 OpenAI/Claude 接口
- Docker Compose 部署
- 响应式 Web 前端

## Goals / Non-Goals

**Goals:**
- 模块化单体架构：FastAPI + React SPA
- RBAC 权限系统
- Agent 核心：LLM 抽象层 + 招聘工具集 + SSE 流式对话
- Agent 记忆系统 + 主动推送
- 招聘全流程 CRUD + Offer 审批流
- 响应式前端（Admin/面试官双视图）

**Non-Goals:**
- 不做考勤、薪资、报销等非招聘模块
- 不做微服务拆分
- 不做移动端原生 App
- 不做实时视频面试

## Decisions

| 决策 | 选择 | 理由 |
|------|------|------|
| 架构模式 | 模块化单体 | 快速原型 + 清晰边界，后期可扩展 |
| 后端框架 | FastAPI | 异步高性能、自动 OpenAPI 文档、适合 Agent 集成 |
| 前端 | React + Ant Design 5 | 丰富后台组件、响应式 |
| 数据库 | PostgreSQL 15 | 成熟可靠、支持 JSONB |
| 权限模型 | RBAC | 灵活可扩展 |
| LLM 集成 | 抽象层 BaseLLM | 多模型可插拔 |
| 部署 | Docker Compose | 一键启动 |

### 未选择方案

- **Django**: 重，FastAPI 更适合 Agent 场景
- **MongoDB**: 招聘数据关系性强，关系型数据库更合适

## Risks / Trade-offs

| 风险 | 缓解措施 |
|------|---------|
| LLM 服务不稳定 | 抽象层支持无缝切换，关键路径有 fallback |
| 原型测试覆盖不足 | 核心业务逻辑必须有测试 |
| 模块边界可能模糊 | 严格目录隔离，共享层最小化 |
