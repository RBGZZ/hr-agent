# LLM Interview Sim

## ADDED Requirements

### Requirement: 双模型面试模拟

系统 SHALL 支持 DeepSeek(面试官) ↔ Qwen(候选人) 的多轮模拟面试。面试官根据岗位 JD 和候选人简历生成提问，候选人依据简历信息回答。面试类型 SHALL 通过 state["interview_type"] 区分 (tech/hr)。

#### Scenario: 技术面第一轮
- **WHEN** interview_type="tech" 且 resume_data 包含 skills
- **THEN** 面试官 SHALL 生成与候选人技能相关的技术问题
- **AND** 候选人 SHALL 基于简历内容作答

#### Scenario: HR面模拟
- **WHEN** interview_type="hr"
- **THEN** 面试官 SHALL 提问软技能、职业规划、薪资期望等内容

### Requirement: 动态轮数控制

面试轮数 SHALL 由面试官 LLM 自主判断。当面试官认为信息收集充分时 SHALL 输出 DONE 信号结束对话。系统 SHALL 设置最大轮数上限 8 轮作为安全阀。

#### Scenario: 面试官判断结束
- **WHEN** 面试官在第 5 轮输出包含 "DONE" 的信号
- **THEN** 模拟面试 SHALL 在第 5 轮结束

#### Scenario: 达到上限强制结束
- **WHEN** 对话达到第 8 轮且面试官未输出 DONE
- **THEN** 系统 SHALL 强制结束面试

### Requirement: 面试记录存储

模拟面试的完整对话记录 SHALL 保存到 AgentState["interview_transcript"]，格式为 `[{role, content, timestamp}]`。

#### Scenario: 面试记录保存
- **WHEN** 模拟面试结束
- **THEN** state["interview_transcript"] SHALL 包含所有轮次的完整对话

### Requirement: 面试后评分

模拟面试结束后 SHALL 自动路由到对应的 InterviewScoreNode 进行评分。技术面使用 Qwen 评分，评分维度与当前 ScoreNode 一致 (score, reasons, highlights, concerns)。

#### Scenario: 不通过直接淘汰
- **WHEN** InterviewScoreNode 输出 score < 60
- **THEN** current_stage SHALL 迁移到 eliminated
