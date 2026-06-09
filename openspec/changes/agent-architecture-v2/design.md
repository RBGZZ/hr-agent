## Context

当前 v1 架构使用通用 ToolDispatcher + 单一 ScoreNode + 硬编码参数。经过 explore 阶段讨论，决定拆分为场景专属工作流、统一工具注册、模拟面试和增强 Web 测试面板。16 人题库已就绪 (来自 deepseek-live-test-bank change)，可直接复用。

约束: 不引入新 pip 依赖，复用已有 openai SDK + PyYAML + FastAPI 栈。

## Goals / Non-Goals

**Goals:**
- 5 个场景专属工作流替代 ToolDispatcher，消除参数硬编码
- 3 个评分节点 (简历/技术面/HR面)，LLM 模拟面试
- ToolRegistry + @tool 装饰器 + CandidateStore 题库驱动
- Web 三栏布局 + Test Bank 浏览器 + 工具调用详情
- EntryNode 主动感知 (获取候选人信息 + 检简历 + 邀请)

**Non-Goals:**
- 真实 BOSS 直聘 API 对接 (仍用 Mock)
- 移动端适配
- 多 HR 并发支持

## Decisions

### D1: 工作流节点 vs 子图

选择独立 LangGraph 节点函数而非子图 (subgraph)。
- 理由: LangGraph 子图增加调试复杂度，独立节点更直观，每个工作流 ~50行
- 替代方案: 子图 —— 过度封装，现阶段不需要

### D2: @tool 装饰器自动注册

选择装饰器模式：函数声明时自动注册到 ToolRegistry。
- 理由: 新增工具只需加 @tool 装饰器，无需手动改 registry
- 替代方案: 显式 `registry.register(Tool(...))` —— 更清晰但更繁琐

### D3: CandidateStore 复用题库

直接加载 `tests/test_data/fixtures/` 中的 resumes.yaml 和 jds.yaml。
- 理由: 16人题库已有 8类30+字段，无需重复造数据
- 替代方案: 独立数据文件 —— 两份数据维护成本翻倍

### D4: 模拟面试模型分配

DeepSeek = 面试官, Qwen = 候选人。
- 理由: 跨模型模拟更真实，Qwen 模仿真人行为自然
- 轮数动态: 面试官自主判断信息收集充分度，输出 DONE 信号或达上限 8 轮

### D5: Web UI 三栏布局

320px Chat | 自适应 Trace | 320px Test Bank。
- 理由: 测试场景需要频繁切换候选人/查看题库，侧栏固定比弹窗高效
- Test Bank 面板可通过 API 加载数据，支持独立滚动

### D6: 阶段枚举变更

新增 4 个 (resume_received, resume_screening, tech_interview, hr_interview)，移除 4 个 (resume_sent, screening, pending_interview, interviewed)。
- 理由: 新阶段更精确反映流程状态，面试拆为技术面和 HR 面

## Risks / Trade-offs

- [Risk] 移除 ToolDispatcher/ScoreNode 导致旧的 route_matrix.yaml 失效 → 简化为 scene→workflow 映射文件
- [Risk] 模拟面试 Token 消耗大 (2 LLM × N 轮) → 默认 N≤8，可配
- [Trade-off] 5 个 workflow 文件 vs 1 个 ToolDispatcher → 文件数增加但每个更短更聚焦
