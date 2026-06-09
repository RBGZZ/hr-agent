## 1. Tool Registry & CandidateStore

- [ ] 1.1 创建 `src/tools/__init__.py`，导出 ToolRegistry 单例、@tool 装饰器
- [ ] 1.2 创建 `src/tools/base.py`：Tool, ToolResult, ToolCall 基类
- [ ] 1.3 创建 `src/tools/registry.py`：ToolRegistry (register/get/list/batch_execute)
- [ ] 1.4 创建 `src/tools/datastore.py`：CandidateStore 从题库加载 16 简历+16 JD
- [ ] 1.5 迁移 5 个工具模块到 `src/tools/` (candidates, communication, resume, interview, pipeline)，每个函数加 @tool 装饰器
- [ ] 1.6 实现 `src/tools/datastore.py` 中 send_message 的自动回复逻辑（简历请求/薪资询问/面试邀约）
- [ ] 1.7 重构 `src/mcp_server/server.py`：从 ToolRegistry 自动生成 MCP 工具列表

## 2. AgentState & Stage 枚举

- [ ] 2.1 扩展 `src/graph/state.py` Stage 枚举：新增 resume_received, resume_screening, tech_interview, hr_interview；移除 resume_sent, screening, pending_interview, interviewed
- [ ] 2.2 新增 AgentState 字段：active_jd_id, interview_time_slot, interview_type, interview_id, has_resume, interview_transcript

## 3. EntryNode 增强

- [ ] 3.1 重写 `src/graph/nodes/entry.py`：自动调用 get_candidate_state + get_candidate_resume
- [ ] 3.2 实现无简历自动邀请逻辑：检查 has_resume + current_stage → 自动 send_message
- [ ] 3.3 自动更新 state 中的 candidate_name, current_stage, has_resume

## 4. SceneRouter 升级

- [ ] 4.1 修改 `src/graph/nodes/scene_router.py`：输出增加 workflow_target 字段
- [ ] 4.2 创建 scene→workflow 映射：greeting/salary_talk/… → "message_workflow" 等
- [ ] 4.3 更新 route_matrix.yaml 简化为场景→工作流映射

## 5. 5 个场景工作流节点

- [ ] 5.1 创建 `src/graph/nodes/workflows/__init__.py`
- [ ] 5.2 实现 `message_workflow.py`：处理 19 个纯消息场景
- [ ] 5.3 实现 `resume_screen_workflow.py`：get_resume + match_jd → ResumeScoreNode
- [ ] 5.4 实现 `interview_invite_workflow.py`：schedule_interview → 阶段迁移
- [ ] 5.5 实现 `interview_feedback_workflow.py`：get_interview_feedback → InterviewScoreNode
- [ ] 5.6 实现 `interview_sim_workflow.py`：双 LLM 多轮对话模拟面试

## 6. 评分节点

- [ ] 6.1 创建 `src/graph/nodes/scores/__init__.py`
- [ ] 6.2 实现 `resume_score.py`：DeepSeek 简历评分 (复用 score_candidate)
- [ ] 6.3 实现 `interview_score.py`：Qwen 面试评分 (可复用给技术面和 HR 面)

## 7. Graph 重构

- [ ] 7.1 修改 `src/graph/graph.py`：build_graph() 注册新节点 + 场景路由
- [ ] 7.2 修改 `src/graph/edges.py`：scene→workflow 路由、workflow→score 路由、score→decision 路由、decision→eliminated/offer 路由
- [ ] 7.3 增强 `stream_graph()`：tool_call_start/tool_call_done/candidate_info 事件推送
- [ ] 7.4 移除 `src/graph/nodes/tool_dispatcher.py` 和 `src/graph/nodes/score.py`

## 8. Web 服务器增强

- [ ] 8.1 新增 REST API：GET /api/candidates, GET /api/candidates/{id}, GET /api/jds, GET /api/jds/{id}
- [ ] 8.2 WebSocket 增强：candidate_info 事件 + tool_call_start/tool_call_done 事件转发
- [ ] 8.3 initial_state 从 CandidateStore 动态获取候选人初始对话

## 9. Web 前端重构

- [ ] 9.1 拆分 CSS → `src/web/static/style.css`
- [ ] 9.2 拆分 JS → `src/web/static/app.js`
- [ ] 9.3 重写 `src/web/static/index.html`：三栏布局骨架
- [ ] 9.4 实现 Test Bank 面板：候选人列表 + JD 列表 + 展开详情 + 切换候选人
- [ ] 9.5 实现工具调用详情卡片：tool_call_start/done 事件渲染 params + result
- [ ] 9.6 实现候选人信息头：candidate_info 事件更新
- [ ] 9.7 增强 Trace 面板：工具调用子卡片 + 阶段迁移高亮

## 10. 测试与验证

- [ ] 10.1 更新现有测试以适应新 Stage 枚举
- [ ] 10.2 新增 test_tool_registry.py：注册/获取/批量/装饰器
- [ ] 10.3 新增 test_datastore.py：CandidateStore 加载/查询/自动回复
- [ ] 10.4 新增 test_workflows.py：5 个工作流节点单元测试
- [ ] 10.5 更新 test_e2e.py：新架构端到端流程
- [ ] 10.6 验证 86 核心测试通过
- [ ] 10.7 llm-interview-sim 集成测试 (slow, 需双 API Key)
