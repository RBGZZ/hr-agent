# Web Test Console

## ADDED Requirements

### Requirement: 三栏布局

Web 界面 SHALL 采用三栏布局：Chat (320px 左) | Trace (自适应 中) | Test Bank (320px 右)。

#### Scenario: 布局响应
- **WHEN** 浏览器视口宽度 ≥ 1280px
- **THEN** 三栏并排显示

### Requirement: Test Bank 题库浏览器

右侧 Test Bank 面板 SHALL 通过 REST API 加载候选人和 JD 列表。每个候选人条目 SHALL 展示 name, profile, skills, stage。点击 SHALL 展开完整简历 (education, experience, certifications, salary)。JD 列表 SHALL 展示 title, department, salary_range。

#### Scenario: 候选人列表加载
- **WHEN** 页面加载完成
- **THEN** GET /api/candidates SHALL 返回 16 个候选人摘要
- **AND** Test Bank 面板 SHALL 渲染候选人列表

#### Scenario: 候选人详情展开
- **WHEN** 点击候选人条目
- **THEN** SHALL 展开显示完整简历 (8类字段)

### Requirement: 工具调用详情卡片

Trace 面板中的 tool_dispatcher 事件卡片 SHALL 展开显示每个工具调用的参数和结果。每个工具调用 SHALL 显示 params (输入) 和 result.data (输出)。

#### Scenario: 工具详情渲染
- **WHEN** tool_call_done 事件到达
- **THEN** Trace 面板 SHALL 在对应节点卡片中追加工具调用子卡片
- **AND** 子卡片 SHALL 显示 tool_name, params, result.summary, duration_ms

### Requirement: 候选人信息头

Chat 面板顶部 SHALL 显示当前候选人的基本信息 (name, stage, has_resume, tags)。此信息来自 candidate_info WebSocket 事件。

#### Scenario: 候选人信息更新
- **WHEN** candidate_info 事件到达
- **THEN** Chat 面板头部 SHALL 更新为 "张三 | screening | 有简历 | Java, Spring"

### Requirement: REST API

系统 SHALL 提供以下 REST 端点：GET /api/candidates (16 候选人列表), GET /api/candidates/{id} (单个详情), GET /api/jds (16 JD 列表), GET /api/jds/{id} (JD 详情)。

#### Scenario: API 响应
- **WHEN** GET /api/candidates/c001
- **THEN** 返回完整候选人画像 JSON (basic, education, experience, skills, certifications, languages, projects, salary)
