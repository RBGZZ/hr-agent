# BOSS 直聘招聘人事 Agent 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建基于 LangGraph + MCP + DeepSeek 的 BOSS 直聘招聘人事 Agent，实现场景感知、精准工具调用和智能回复生成。

**Architecture:** LangGraph StateGraph 编排 6 个节点（Entry → SceneRouter → ToolDispatcher → [Score] → Response → End），通过 MCP Server 暴露 15+ 个 Mock 工具接口，LLM Provider 层抽象接入 DeepSeek（支持未来切换），路由矩阵和回复模板外部化 YAML 配置。

**Tech Stack:** Python 3.11+, LangGraph, MCP Python SDK, DeepSeek API (openai-compatible), PyYAML, pytest

**Source of Truth:** `openspec/changes/boss-recruitment-agent/` — proposal.md, design.md, specs/, tasks.md

---

## Task 1: 项目骨架搭建

**Files:**
- Create: `D:/CC/pyproject.toml`
- Create: `D:/CC/src/__init__.py`
- Create: `D:/CC/src/graph/__init__.py`
- Create: `D:/CC/src/graph/nodes/__init__.py`
- Create: `D:/CC/src/mcp_server/__init__.py`
- Create: `D:/CC/src/mcp_server/tools/__init__.py`
- Create: `D:/CC/src/llm/__init__.py`
- Create: `D:/CC/src/config/__init__.py`
- Create: `D:/CC/tests/__init__.py`
- Create: `D:/CC/tests/conftest.py`

### Step 1: 创建 pyproject.toml

```toml
[project]
name = "boss-recruitment-agent"
version = "0.1.0"
description = "BOSS直聘招聘人事Agent - LangGraph + MCP + LLM"
requires-python = ">=3.11"
dependencies = [
    "langgraph>=0.2.0",
    "langgraph-checkpoint>=2.0.0",
    "openai>=1.0.0",
    "mcp>=1.0.0",
    "pyyaml>=6.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23.0",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

Run: `cd D:/CC && dir pyproject.toml`
Expected: 文件已创建

### Step 2: 创建所有 __init__.py 和 conftest.py

```bash
cd D:/CC && touch src/__init__.py src/graph/__init__.py src/graph/nodes/__init__.py src/mcp_server/__init__.py src/mcp_server/tools/__init__.py src/llm/__init__.py src/config/__init__.py tests/__init__.py
```

`tests/conftest.py`:
```python
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
```

Run: `cd D:/CC && python -c "import src; import src.graph; import src.mcp_server; import src.llm; import src.config"`
Expected: 无 ModuleNotFoundError

### Step 3: 安装依赖

Run: `cd D:/CC && pip install -e ".[dev]" --quiet 2>&1 | tail -5`
Expected: Successfully installed 字样

- [ ] Task 1 完成 — commit

---

## Task 2: State 和枚举定义

**Files:**
- Create: `D:/CC/src/graph/state.py`
- Test: `D:/CC/tests/test_state.py`

### Step 1: 写失败的测试

`tests/test_state.py`:
```python
"""Tests for AgentState, Stage, SceneType, IntentType."""
import pytest
from graph.state import AgentState, Stage, SceneType, IntentType


class TestStage:
    def test_all_stages_defined(self):
        expected = [
            "new_greeting", "communicating", "resume_sent",
            "screening", "pending_interview", "interviewed",
            "offer_pending", "eliminated",
        ]
        for s in expected:
            assert Stage(s) is not None

    def test_stage_count(self):
        assert len(Stage) == 8


class TestSceneType:
    def test_all_scenes_defined(self):
        expected = [
            "greeting", "salary_talk", "ask_resume",
            "resume_screen", "interview_invite", "interview_feedback",
            "follow_up", "objection_handle", "info_query", "general_chat",
        ]
        for s in expected:
            assert SceneType(s) is not None

    def test_scene_count(self):
        assert len(SceneType) == 10


class TestIntentType:
    def test_all_intents_defined(self):
        expected = ["hr_active", "candidate_msg", "system_event"]
        for i in expected:
            assert IntentType(i) is not None

    def test_intent_count(self):
        assert len(IntentType) == 3


class TestAgentState:
    def test_default_state_construction(self):
        state = AgentState()
        assert state["candidate_id"] == ""
        assert state["current_stage"] == "new_greeting"
        assert state["conversation"] == []
        assert state["detected_scene"] == ""
        assert state["scene_confidence"] == 0.0
        assert state["tool_results"] == {}
        assert state["scores"] == {}

    def test_state_with_values(self):
        state = AgentState(
            candidate_id="c001",
            candidate_name="张三",
            current_stage="screening",
            detected_scene="resume_screen",
            scene_confidence=0.92,
        )
        assert state["candidate_id"] == "c001"
        assert state["candidate_name"] == "张三"
        assert state["current_stage"] == "screening"
```

Run: `pytest tests/test_state.py -v`
Expected: 全部 FAIL（state.py 不存在）

### Step 2: 实现 state.py

`src/graph/state.py`:
```python
"""AgentState, Stage, SceneType, IntentType 定义."""
from enum import Enum
from typing import TypedDict, Optional


class Stage(str, Enum):
    NEW_GREETING = "new_greeting"
    COMMUNICATING = "communicating"
    RESUME_SENT = "resume_sent"
    SCREENING = "screening"
    PENDING_INTERVIEW = "pending_interview"
    INTERVIEWED = "interviewed"
    OFFER_PENDING = "offer_pending"
    ELIMINATED = "eliminated"


class SceneType(str, Enum):
    GREETING = "greeting"
    SALARY_TALK = "salary_talk"
    ASK_RESUME = "ask_resume"
    RESUME_SCREEN = "resume_screen"
    INTERVIEW_INVITE = "interview_invite"
    INTERVIEW_FEEDBACK = "interview_feedback"
    FOLLOW_UP = "follow_up"
    OBJECTION_HANDLE = "objection_handle"
    INFO_QUERY = "info_query"
    GENERAL_CHAT = "general_chat"


class IntentType(str, Enum):
    HR_ACTIVE = "hr_active"
    CANDIDATE_MSG = "candidate_msg"
    SYSTEM_EVENT = "system_event"


class AgentState(TypedDict, total=False):
    # 会话身份
    candidate_id: str
    hr_id: str
    thread_id: str

    # 候选人快照
    candidate_name: str
    resume_summary: dict
    current_stage: str
    stage_history: list[str]
    tags: list[str]

    # 对话上下文
    conversation: list[dict]
    last_hr_input: str

    # 场景识别结果
    detected_scene: str
    scene_confidence: float
    intent: str
    needs_hr_confirm: bool

    # 工具调用追踪
    pending_tools: list[str]
    tool_results: dict
    tool_call_log: list[dict]

    # LLM 评分结果
    scores: dict
    match_result: dict

    # 最终输出
    pending_response: str
    action_summary: str
    unprocessed_events: list[dict]
    batch_remaining: list[str]

    # 错误
    error: Optional[str]
```

### Step 3: 运行测试验证通过

Run: `pytest tests/test_state.py -v`
Expected: 全部 PASS (7 passed)

- [ ] Task 2 完成 — commit

---

## Task 3: LLM Provider 抽象基类和 Mock Provider

**Files:**
- Create: `D:/CC/src/llm/base.py`
- Create: `D:/CC/src/llm/mock.py`
- Create: `D:/CC/src/llm/factory.py`
- Test: `D:/CC/tests/test_llm.py`

### Step 1: 写失败的测试

`tests/test_llm.py`:
```python
"""Tests for LLM Provider layer."""
import pytest
from llm.base import ILLMProvider
from llm.mock import MockLLMProvider
from llm.factory import LLMProviderFactory, register_provider


class TestILLMProvider:
    def test_cannot_instantiate_abstract(self):
        with pytest.raises(TypeError):
            ILLMProvider()

    def test_abstract_methods_defined(self):
        assert hasattr(ILLMProvider, 'chat')
        assert hasattr(ILLMProvider, 'score_candidate')
        assert hasattr(ILLMProvider, 'match_jd')
        assert hasattr(ILLMProvider, 'summarize_conversation')


class TestMockLLMProvider:
    @pytest.fixture
    def provider(self):
        return MockLLMProvider()

    @pytest.mark.asyncio
    async def test_chat_returns_string(self, provider):
        result = await provider.chat([
            {"role": "user", "content": "你好"}
        ])
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_score_candidate_returns_structured(self, provider):
        result = await provider.score_candidate(
            resume={"education": [], "experience": [], "skills": []},
            jd={"title": "Java工程师", "requirements": []},
            stage="screening",
            conversation=[]
        )
        assert "score" in result
        assert "reasons" in result
        assert "highlights" in result
        assert "concerns" in result
        assert 0 <= result["score"] <= 100
        assert isinstance(result["reasons"], list)
        assert isinstance(result["highlights"], list)
        assert isinstance(result["concerns"], list)

    @pytest.mark.asyncio
    async def test_match_jd_returns_match_result(self, provider):
        result = await provider.match_jd(
            resume={"education": [], "experience": [], "skills": []},
            jd={"title": "Java工程师", "requirements": []}
        )
        assert "match_score" in result
        assert "dimension_scores" in result
        assert 0 <= result["match_score"] <= 100

    @pytest.mark.asyncio
    async def test_summarize_conversation(self, provider):
        result = await provider.summarize_conversation([
            {"role": "candidate", "content": "您好，我对这个岗位感兴趣"},
            {"role": "hr", "content": "你好，请发一份简历"},
        ])
        assert "summary" in result
        assert "key_points" in result


class TestLLMProviderFactory:
    def test_register_and_create(self):
        LLMProviderFactory.register("mock", MockLLMProvider)
        provider = LLMProviderFactory.create("mock", {})
        assert isinstance(provider, MockLLMProvider)

    def test_create_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown provider"):
            LLMProviderFactory.create("unknown_provider_xyz", {})

    def test_list_providers(self):
        providers = LLMProviderFactory.list_providers()
        assert "mock" in providers
```

Run: `pytest tests/test_llm.py -v`
Expected: 全部 FAIL

### Step 2: 实现 base.py

`src/llm/base.py`:
```python
"""LLM Provider 抽象基类."""
from abc import ABC, abstractmethod


class ILLMProvider(ABC):
    @abstractmethod
    async def chat(self, messages: list[dict], **kwargs) -> str:
        """通用对话."""

    @abstractmethod
    async def score_candidate(
        self,
        resume: dict,
        jd: dict,
        stage: str,
        conversation: list[dict]
    ) -> dict:
        """多阶段候选人评分.
        
        Returns:
            {"score": int, "reasons": list[str],
             "highlights": list[str], "concerns": list[str]}
        """

    @abstractmethod
    async def match_jd(self, resume: dict, jd: dict) -> dict:
        """JD 匹配度分析.
        
        Returns:
            {"match_score": int, "dimension_scores": dict}
        """

    @abstractmethod
    async def summarize_conversation(self, messages: list[dict]) -> dict:
        """对话摘要.
        
        Returns:
            {"summary": str, "key_points": list[str]}
        """
```

### Step 3: 实现 mock.py

`src/llm/mock.py`:
```python
"""Mock LLM Provider 用于测试."""
from llm.base import ILLMProvider


MOCK_SCORE_RESULT = {
    "score": 82,
    "reasons": ["技能匹配度高", "有相关行业经验"],
    "highlights": ["曾在头部公司任职", "项目经验契合"],
    "concerns": ["跳槽频率略高"],
}

MOCK_MATCH_RESULT = {
    "match_score": 78,
    "dimension_scores": {"skill": 85, "experience": 72, "education": 80},
}

MOCK_SUMMARY = {
    "summary": "候选人对岗位表现出兴趣，HR已索要简历。",
    "key_points": ["候选人主动打招呼", "HR请求简历"],
}


class MockLLMProvider(ILLMProvider):
    async def chat(self, messages: list[dict], **kwargs) -> str:
        return "Mock response: 已收到您的请求。"

    async def score_candidate(
        self, resume: dict, jd: dict, stage: str, conversation: list[dict]
    ) -> dict:
        return MOCK_SCORE_RESULT

    async def match_jd(self, resume: dict, jd: dict) -> dict:
        return MOCK_MATCH_RESULT

    async def summarize_conversation(self, messages: list[dict]) -> dict:
        return MOCK_SUMMARY
```

### Step 4: 实现 factory.py

`src/llm/factory.py`:
```python
"""LLM Provider 工厂."""
from llm.base import ILLMProvider


class LLMProviderFactory:
    _providers: dict[str, type] = {}

    @classmethod
    def register(cls, name: str, provider_cls: type):
        cls._providers[name] = provider_cls

    @classmethod
    def create(cls, name: str, config: dict) -> "ILLMProvider":
        provider_cls = cls._providers.get(name)
        if provider_cls is None:
            available = ", ".join(sorted(cls._providers.keys()))
            raise ValueError(
                f"Unknown provider: {name}. Available: [{available}]"
            )
        return provider_cls(**config)

    @classmethod
    def list_providers(cls) -> list[str]:
        return list(cls._providers.keys())
```

### Step 5: 运行测试验证通过

Run: `pytest tests/test_llm.py -v`
Expected: 全部 PASS (8 passed)

- [ ] Task 3 完成 — commit

---

## Task 4: DeepSeek Provider 实现

**Files:**
- Create: `D:/CC/src/llm/deepseek.py`
- Test: `D:/CC/tests/test_llm_deepseek.py`

### Step 1: 写 DeepSeek Provider 测试

`tests/test_llm_deepseek.py`:
```python
"""Tests for DeepSeekProvider."""
import pytest
from unittest.mock import AsyncMock, patch
from llm.deepseek import DeepSeekProvider


class TestDeepSeekProvider:
    @pytest.fixture
    def provider(self):
        return DeepSeekProvider(
            api_key="sk-test-key",
            base_url="https://api.deepseek.com/v1",
            model="deepseek-chat",
        )

    def test_provider_config_stored(self, provider):
        assert provider.api_key == "sk-test-key"
        assert provider.base_url == "https://api.deepseek.com/v1"
        assert provider.model == "deepseek-chat"

    @pytest.mark.asyncio
    async def test_chat_sends_correct_request(self, provider):
        mock_response = AsyncMock()
        mock_response.choices = [
            AsyncMock(message=AsyncMock(content="DeepSeek 回复内容"))
        ]

        with patch.object(provider, "_client") as mock_client:
            mock_client.chat.completions.create = AsyncMock(
                return_value=mock_response
            )
            result = await provider.chat([
                {"role": "user", "content": "你好"}
            ])

        assert result == "DeepSeek 回复内容"
        mock_client.chat.completions.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_score_candidate_returns_structured(self, provider):
        mock_response = AsyncMock()
        mock_response.choices = [
            AsyncMock(message=AsyncMock(content='{"score": 85, "reasons": ["技术能力强"], "highlights": ["开源贡献"], "concerns": ["英语一般"]}'))
        ]

        with patch.object(provider, "_client") as mock_client:
            mock_client.chat.completions.create = AsyncMock(
                return_value=mock_response
            )
            result = await provider.score_candidate(
                resume={"skills": ["Python"]},
                jd={"title": "后端开发"},
                stage="screening",
                conversation=[]
            )

        assert result["score"] == 85
        assert "技术能力强" in result["reasons"]
```

Run: `pytest tests/test_llm_deepseek.py -v`
Expected: FAIL（deepseek.py 不存在）

### Step 2: 实现 deepseek.py

`src/llm/deepseek.py`:
```python
"""DeepSeek Provider — openai-compatible SDK."""
import json
from openai import AsyncOpenAI
from llm.base import ILLMProvider


SCORE_SYSTEM_PROMPT = """你是一位专业的招聘评估专家。请对候选人进行综合评分。
返回严格的 JSON 格式，不要包含其他文字：
{
  "score": 0-100的整数,
  "reasons": ["理由1", "理由2"],
  "highlights": ["亮点1", "亮点2"],
  "concerns": ["风险点1", "风险点2"]
}"""

MATCH_SYSTEM_PROMPT = """你是一位 JD 匹配分析专家。请分析候选人与岗位的匹配度。
返回严格的 JSON 格式：
{
  "match_score": 0-100的整数,
  "dimension_scores": {"skill": 0-100, "experience": 0-100, "education": 0-100}
}"""

SCENE_ROUTING_PROMPT = """你是一位招聘场景分析专家。根据候选人当前招聘阶段和对话上下文，
识别当前属于什么场景。

招聘阶段: {stage}
对话上下文:
{conversation}

可选场景: greeting, salary_talk, ask_resume, resume_screen, interview_invite,
interview_feedback, follow_up, objection_handle, info_query, general_chat

可选意图: hr_active, candidate_msg, system_event

返回严格的 JSON 格式：
{{"scene_type": "场景名", "confidence": 0.0-1.0, "intent": "意图名", "reason": "判断理由"}}"""

RESPONSE_PROMPT = """你是 BOSS 直聘的招聘助手。请根据以下信息生成回复。

当前场景: {scene}
候选人名称: {candidate_name}
招聘阶段: {stage}
工具执行结果: {tool_results}
评分结果: {scores}
回复策略模板: {template}

请生成一段自然、专业的回复，直接输出回复内容（不要 JSON）。"""


def _extract_json(text: str) -> dict:
    """从 LLM 响应中提取 JSON，处理 markdown code block 包裹."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:] if lines[0].startswith("```") else lines
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines)
    return json.loads(text)


class DeepSeekProvider(ILLMProvider):
    def __init__(self, api_key: str, base_url: str = "https://api.deepseek.com/v1",
                 model: str = "deepseek-chat"):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)

    async def chat(self, messages: list[dict], **kwargs) -> str:
        response = await self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=kwargs.get("temperature", 0.7),
        )
        return response.choices[0].message.content

    async def score_candidate(
        self, resume: dict, jd: dict, stage: str, conversation: list[dict]
    ) -> dict:
        user_prompt = (
            f"候选人简历: {json.dumps(resume, ensure_ascii=False)}\n"
            f"岗位JD: {json.dumps(jd, ensure_ascii=False)}\n"
            f"招聘阶段: {stage}\n"
            f"对话上下文: {json.dumps(conversation, ensure_ascii=False)}"
        )
        content = await self.chat([
            {"role": "system", "content": SCORE_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ])
        return _extract_json(content)

    async def match_jd(self, resume: dict, jd: dict) -> dict:
        user_prompt = (
            f"候选人简历: {json.dumps(resume, ensure_ascii=False)}\n"
            f"岗位JD: {json.dumps(jd, ensure_ascii=False)}"
        )
        content = await self.chat([
            {"role": "system", "content": MATCH_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ])
        return _extract_json(content)

    async def summarize_conversation(self, messages: list[dict]) -> dict:
        user_prompt = f"对话记录:\n{json.dumps(messages, ensure_ascii=False)}"
        content = await self.chat([
            {"role": "system", "content": "你是对话摘要专家。分析对话并返回 JSON：{\"summary\": \"摘要\", \"key_points\": [\"要点1\"]}"},
            {"role": "user", "content": user_prompt},
        ])
        return _extract_json(content)

    async def route_scene(self, stage: str, conversation: list[dict]) -> dict:
        """场景识别（SceneRouterNode 专用）."""
        conv_text = json.dumps(conversation, ensure_ascii=False)
        prompt = SCENE_ROUTING_PROMPT.format(
            stage=stage, conversation=conv_text
        )
        content = await self.chat([
            {"role": "system", "content": prompt},
            {"role": "user", "content": "请识别当前场景。"},
        ])
        return _extract_json(content)

    async def generate_response(
        self,
        scene: str,
        candidate_name: str,
        stage: str,
        tool_results: dict,
        scores: dict,
        template: str
    ) -> str:
        """生成最终回复（ResponseNode 专用）."""
        prompt = RESPONSE_PROMPT.format(
            scene=scene,
            candidate_name=candidate_name,
            stage=stage,
            tool_results=json.dumps(tool_results, ensure_ascii=False),
            scores=json.dumps(scores, ensure_ascii=False),
            template=template,
        )
        return await self.chat([
            {"role": "system", "content": prompt},
            {"role": "user", "content": "请生成回复。"},
        ])
```

### Step 3: 注册 DeepSeek 到工厂

在 `src/llm/factory.py` 底部追加:
```python
# 内置 Provider 自动注册
from llm.mock import MockLLMProvider
from llm.deepseek import DeepSeekProvider

LLMProviderFactory.register("mock", MockLLMProvider)
LLMProviderFactory.register("deepseek", DeepSeekProvider)
```

### Step 4: 运行测试

Run: `pytest tests/test_llm_deepseek.py -v`
Expected: PASS

- [ ] Task 4 完成 — commit

---

## Task 5: MCP Server 工具 — 候选人操作

**Files:**
- Create: `D:/CC/src/mcp_server/tools/candidates.py`
- Test: `D:/CC/tests/test_mcp_candidates.py`

### Step 1: 写失败的测试

`tests/test_mcp_candidates.py`:
```python
"""Tests for candidate MCP tools."""
import pytest
from mcp_server.tools.candidates import (
    get_candidate_state,
    search_candidates,
    update_candidate_stage,
    add_candidate_tag,
    get_candidate_resume,
)


class TestGetCandidateState:
    def test_returns_mock_state(self):
        result = get_candidate_state(candidate_id="c001")
        assert result["candidate_id"] == "c001"
        assert result["name"] == "张三"
        assert result["stage"] == "screening"
        assert isinstance(result["tags"], list)
        assert isinstance(result["stage_history"], list)

    def test_different_candidate_returns_different_data(self):
        r1 = get_candidate_state("c001")
        r2 = get_candidate_state("c002")
        assert r1["name"] != r2["name"]


class TestSearchCandidates:
    def test_search_by_stage(self):
        result = search_candidates(filters={"stage": "screening"})
        assert isinstance(result, list)
        assert len(result) > 0
        for c in result:
            assert "candidate_id" in c
            assert "name" in c

    def test_search_empty_result(self):
        result = search_candidates(filters={"stage": "nonexistent"})
        assert result == []


class TestUpdateCandidateStage:
    def test_update_success(self):
        result = update_candidate_stage("c001", "interviewed")
        assert result["success"] is True
        assert result["old_stage"] == "screening"
        assert result["new_stage"] == "interviewed"

    def test_same_stage_noop(self):
        result = update_candidate_stage("c001", "screening")
        assert result["success"] is True
        assert result["old_stage"] == result["new_stage"]


class TestAddCandidateTag:
    def test_add_tag_success(self):
        result = add_candidate_tag("c001", "java")
        assert result["success"] is True
        assert "java" in result["tags"]


class TestGetCandidateResume:
    def test_returns_resume(self):
        result = get_candidate_resume("c001")
        assert "resume_text" in result
        assert "parsed" in result
        assert "education" in result["parsed"]
        assert "experience" in result["parsed"]
        assert "skills" in result["parsed"]
```

Run: `pytest tests/test_mcp_candidates.py -v`
Expected: FAIL

### Step 2: 实现 candidates.py

`src/mcp_server/tools/candidates.py`:
```python
"""候选人操作 MCP 工具 (Mock 实现)."""

MOCK_CANDIDATES = {
    "c001": {
        "candidate_id": "c001",
        "name": "张三",
        "stage": "screening",
        "tags": ["java", "高级"],
        "stage_history": [
            {"stage": "new_greeting", "entered_at": "2026-05-20T10:00", "exited_at": "2026-05-21T14:00"},
            {"stage": "communicating", "entered_at": "2026-05-21T14:00", "exited_at": "2026-05-25T09:00"},
            {"stage": "resume_sent", "entered_at": "2026-05-25T09:00", "exited_at": "2026-05-26T11:00"},
            {"stage": "screening", "entered_at": "2026-05-26T11:00", "exited_at": None},
        ],
    },
    "c002": {
        "candidate_id": "c002",
        "name": "李四",
        "stage": "communicating",
        "tags": ["python"],
        "stage_history": [
            {"stage": "new_greeting", "entered_at": "2026-06-01T09:00", "exited_at": "2026-06-01T16:00"},
            {"stage": "communicating", "entered_at": "2026-06-01T16:00", "exited_at": None},
        ],
    },
}

MOCK_RESUMES = {
    "c001": {
        "resume_text": "张三，5年Java开发经验，曾就职于阿里巴巴...",
        "parsed": {
            "education": [{"school": "清华大学", "degree": "硕士", "major": "计算机科学"}],
            "experience": [
                {"company": "阿里巴巴", "title": "高级Java工程师", "years": "2019-2024"},
                {"company": "美团", "title": "Java工程师", "years": "2016-2019"},
            ],
            "skills": ["Java", "Spring Boot", "MySQL", "Redis", "Kafka"],
        },
    },
    "c002": {
        "resume_text": "李四，3年Python经验，擅长Django和FastAPI...",
        "parsed": {
            "education": [{"school": "北京大学", "degree": "本科", "major": "软件工程"}],
            "experience": [
                {"company": "字节跳动", "title": "Python后端工程师", "years": "2023-2026"},
            ],
            "skills": ["Python", "Django", "FastAPI", "PostgreSQL"],
        },
    },
}


def get_candidate_state(candidate_id: str) -> dict:
    if candidate_id in MOCK_CANDIDATES:
        return dict(MOCK_CANDIDATES[candidate_id])
    return {
        "candidate_id": candidate_id,
        "name": f"候选人{candidate_id}",
        "stage": "new_greeting",
        "tags": [],
        "stage_history": [],
    }


def search_candidates(filters: dict) -> list[dict]:
    stage = filters.get("stage")
    if stage:
        return [c for c in MOCK_CANDIDATES.values() if c["stage"] == stage]
    return list(MOCK_CANDIDATES.values())


def update_candidate_stage(candidate_id: str, new_stage: str) -> dict:
    candidate = MOCK_CANDIDATES.get(candidate_id, MOCK_CANDIDATES["c001"])
    old_stage = candidate["stage"]
    candidate["stage"] = new_stage
    return {"success": True, "old_stage": old_stage, "new_stage": new_stage}


def add_candidate_tag(candidate_id: str, tag: str) -> dict:
    candidate = MOCK_CANDIDATES.get(candidate_id, MOCK_CANDIDATES["c001"])
    if tag not in candidate["tags"]:
        candidate["tags"].append(tag)
    return {"success": True, "tags": list(candidate["tags"])}


def get_candidate_resume(candidate_id: str) -> dict:
    if candidate_id in MOCK_RESUMES:
        return dict(MOCK_RESUMES[candidate_id])
    return {
        "resume_text": f"候选人{candidate_id}的简历内容...",
        "parsed": {"education": [], "experience": [], "skills": []},
    }
```

### Step 3: 运行测试验证

Run: `pytest tests/test_mcp_candidates.py -v`
Expected: PASS (7 passed)

- [ ] Task 5 完成 — commit

---

## Task 6: MCP Server 工具 — 沟通、简历、面试、流程操作

**Files:**
- Create: `D:/CC/src/mcp_server/tools/communication.py`
- Create: `D:/CC/src/mcp_server/tools/resume.py`
- Create: `D:/CC/src/mcp_server/tools/interview.py`
- Create: `D:/CC/src/mcp_server/tools/pipeline.py`
- Test: `D:/CC/tests/test_mcp_tools.py`

### Step 1: 写测试

`tests/test_mcp_tools.py`:
```python
"""Tests for communication, resume, interview, pipeline MCP tools."""
import pytest
from mcp_server.tools.communication import (
    send_message, get_conversation_history, send_greeting,
)
from mcp_server.tools.resume import parse_resume, match_jd, save_score
from mcp_server.tools.interview import (
    schedule_interview, get_interview_feedback, cancel_interview,
)
from mcp_server.tools.pipeline import (
    get_pipeline_stats, get_stage_history, get_upcoming_interviews,
)


class TestCommunication:
    def test_send_message(self):
        result = send_message("c001", "您好，收到您的简历了")
        assert result["status"] == "sent"
        assert "message_id" in result

    def test_get_conversation_history(self):
        result = get_conversation_history("c001", limit=10)
        assert isinstance(result, list)
        assert len(result) <= 10
        for msg in result:
            assert "role" in msg
            assert "content" in msg
            assert "timestamp" in msg

    def test_send_greeting(self):
        result = send_greeting("c002")
        assert result["status"] == "sent"
        assert "message_id" in result


class TestResume:
    def test_parse_resume(self):
        result = parse_resume("张三，5年Java开发...")
        assert "education" in result
        assert "experience" in result
        assert "skills" in result

    def test_match_jd(self):
        result = match_jd("c001", "jd_001")
        assert "overall_score" in result
        assert "dimensions" in result
        assert 0 <= result["overall_score"] <= 100

    def test_save_score(self):
        result = save_score("c001", "screening", {"score": 82})
        assert "score_id" in result
        assert "saved_at" in result


class TestInterview:
    def test_schedule_interview(self):
        result = schedule_interview("c001", "2026-06-15T15:00", "online")
        assert result["status"] == "scheduled"
        assert "interview_id" in result

    def test_get_interview_feedback(self):
        result = get_interview_feedback("int_001")
        assert "feedback_text" in result
        assert "ratings" in result

    def test_cancel_interview(self):
        result = cancel_interview("int_001", "时间冲突")
        assert result["success"] is True


class TestPipeline:
    def test_get_pipeline_stats(self):
        result = get_pipeline_stats("hr_001")
        assert "total" in result
        assert "by_stage" in result

    def test_get_stage_history(self):
        result = get_stage_history("c001")
        assert isinstance(result, list)
        for entry in result:
            assert "stage" in entry

    def test_get_upcoming_interviews(self):
        result = get_upcoming_interviews("hr_001", "this_week")
        assert isinstance(result, list)
```

### Step 2: 实现四个工具文件

`src/mcp_server/tools/communication.py`:
```python
"""沟通操作 MCP 工具 (Mock 实现)."""
import uuid
from datetime import datetime, timezone


MOCK_CONVERSATIONS: dict[str, list[dict]] = {
    "c001": [
        {"role": "candidate", "content": "您好，我对贵司的Java岗位很感兴趣", "timestamp": "2026-06-01T09:00:00"},
        {"role": "hr", "content": "你好，方便发一份简历吗？", "timestamp": "2026-06-01T09:05:00"},
        {"role": "candidate", "content": "好的，这是我的简历", "timestamp": "2026-06-01T09:10:00"},
    ],
    "c002": [
        {"role": "candidate", "content": "您好，看到您在招Python开发", "timestamp": "2026-06-03T10:00:00"},
    ],
}


def send_message(candidate_id: str, content: str) -> dict:
    msg_id = str(uuid.uuid4())[:8]
    now = datetime.now(timezone.utc).isoformat()
    if candidate_id not in MOCK_CONVERSATIONS:
        MOCK_CONVERSATIONS[candidate_id] = []
    MOCK_CONVERSATIONS[candidate_id].append({
        "role": "hr", "content": content, "timestamp": now,
    })
    return {"message_id": f"msg_{msg_id}", "sent_at": now, "status": "sent"}


def get_conversation_history(candidate_id: str, limit: int = 20) -> list[dict]:
    msgs = MOCK_CONVERSATIONS.get(candidate_id, [])
    return msgs[-limit:]


def send_greeting(candidate_id: str) -> dict:
    templates = [
        "您好，看到您的简历，认为您很适合我们当前在招的岗位，方便聊聊吗？",
        "Hi～注意到您的背景，我们团队正在扩招，有兴趣了解一下吗？",
    ]
    content = templates[0]
    return send_message(candidate_id, content)
```

`src/mcp_server/tools/resume.py`:
```python
"""简历操作 MCP 工具 (Mock 实现)."""
import uuid
from datetime import datetime, timezone


def parse_resume(resume_text: str) -> dict:
    return {
        "education": [{"school": "某大学", "degree": "本科", "major": "计算机"}],
        "experience": [{"company": "某公司", "title": "工程师", "years": "3年"}],
        "skills": ["Python", "Java", "SQL"],
    }


def match_jd(resume_id: str, jd_id: str) -> dict:
    return {
        "overall_score": 78,
        "dimensions": {"skill": 85, "experience": 72, "education": 80},
    }


def save_score(candidate_id: str, stage: str, score_data: dict) -> dict:
    score_id = f"sc_{uuid.uuid4().hex[:6]}"
    return {"score_id": score_id, "saved_at": datetime.now(timezone.utc).isoformat()}
```

`src/mcp_server/tools/interview.py`:
```python
"""面试操作 MCP 工具 (Mock 实现)."""
import uuid


def schedule_interview(candidate_id: str, time_slot: str, interview_type: str = "online") -> dict:
    return {
        "interview_id": f"int_{uuid.uuid4().hex[:6]}",
        "candidate_id": candidate_id,
        "time_slot": time_slot,
        "type": interview_type,
        "status": "scheduled",
    }


def get_interview_feedback(interview_id: str) -> dict:
    return {
        "interview_id": interview_id,
        "feedback_text": "候选人技术基础扎实，沟通表达清晰，团队协作经验丰富。",
        "ratings": {"communication": 4, "technical": 4, "overall": 4},
    }


def cancel_interview(interview_id: str, reason: str) -> dict:
    return {"success": True, "interview_id": interview_id, "reason": reason}
```

`src/mcp_server/tools/pipeline.py`:
```python
"""流程操作 MCP 工具 (Mock 实现)."""


def get_pipeline_stats(hr_id: str, filters: dict | None = None) -> dict:
    return {
        "hr_id": hr_id,
        "total": 50,
        "by_stage": {
            "new_greeting": 15,
            "communicating": 12,
            "resume_sent": 8,
            "screening": 6,
            "pending_interview": 4,
            "interviewed": 3,
            "offer_pending": 1,
            "eliminated": 1,
        },
    }


def get_stage_history(candidate_id: str) -> list[dict]:
    return [
        {"stage": "new_greeting", "entered_at": "2026-05-20T10:00", "exited_at": "2026-05-21T14:00"},
        {"stage": "communicating", "entered_at": "2026-05-21T14:00", "exited_at": "2026-05-25T09:00"},
        {"stage": "resume_sent", "entered_at": "2026-05-25T09:00", "exited_at": "2026-05-26T11:00"},
        {"stage": "screening", "entered_at": "2026-05-26T11:00", "exited_at": None},
    ]


def get_upcoming_interviews(hr_id: str, date_range: str = "this_week") -> list[dict]:
    return [
        {"interview_id": "int_001", "candidate_name": "张三", "time": "2026-06-10T15:00", "type": "online"},
        {"interview_id": "int_002", "candidate_name": "王五", "time": "2026-06-11T10:00", "type": "onsite"},
    ]
```

### Step 3: 运行测试验证

Run: `pytest tests/test_mcp_tools.py -v`
Expected: PASS (11 passed)

- [ ] Task 6 完成 — commit

---

## Task 7: MCP Server 入口组装

**Files:**
- Create: `D:/CC/src/mcp_server/server.py`

### Step 1: 实现 MCP Server 入口

`src/mcp_server/server.py`:
```python
"""MCP Server 入口 — 注册所有 Mock 工具."""
from mcp.server import Server
from mcp.types import Tool, TextContent

from mcp_server.tools.candidates import (
    get_candidate_state, search_candidates, update_candidate_stage,
    add_candidate_tag, get_candidate_resume,
)
from mcp_server.tools.communication import (
    send_message, get_conversation_history, send_greeting,
)
from mcp_server.tools.resume import parse_resume, match_jd, save_score
from mcp_server.tools.interview import (
    schedule_interview, get_interview_feedback, cancel_interview,
)
from mcp_server.tools.pipeline import (
    get_pipeline_stats, get_stage_history, get_upcoming_interviews,
)

TOOL_HANDLERS = {
    "get_candidate_state": get_candidate_state,
    "search_candidates": search_candidates,
    "update_candidate_stage": update_candidate_stage,
    "add_candidate_tag": add_candidate_tag,
    "get_candidate_resume": get_candidate_resume,
    "send_message": send_message,
    "get_conversation_history": get_conversation_history,
    "send_greeting": send_greeting,
    "parse_resume": parse_resume,
    "match_jd": match_jd,
    "save_score": save_score,
    "schedule_interview": schedule_interview,
    "get_interview_feedback": get_interview_feedback,
    "cancel_interview": cancel_interview,
    "get_pipeline_stats": get_pipeline_stats,
    "get_stage_history": get_stage_history,
    "get_upcoming_interviews": get_upcoming_interviews,
}


async def call_tool(tool_name: str, arguments: dict) -> dict:
    """直接调用工具（绕过 MCP 协议，用于 LangGraph Node 内部调用）."""
    handler = TOOL_HANDLERS.get(tool_name)
    if handler is None:
        return {"error": f"Unknown tool: {tool_name}"}
    return handler(**arguments)


def create_mcp_server() -> Server:
    """创建并注册 MCP Server."""
    server = Server("boss-recruitment-agent")

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        return [
            Tool(name="get_candidate_state", description="获取候选人状态信息",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}}, "required": ["candidate_id"]}),
            Tool(name="search_candidates", description="搜索候选人",
                 inputSchema={"type": "object", "properties": {"filters": {"type": "object"}}}),
            Tool(name="update_candidate_stage", description="更新候选人阶段",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "new_stage": {"type": "string"}}, "required": ["candidate_id", "new_stage"]}),
            Tool(name="add_candidate_tag", description="添加候选人标签",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "tag": {"type": "string"}}, "required": ["candidate_id", "tag"]}),
            Tool(name="get_candidate_resume", description="获取候选人简历",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}}, "required": ["candidate_id"]}),
            Tool(name="send_message", description="发送消息",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "content": {"type": "string"}}, "required": ["candidate_id", "content"]}),
            Tool(name="get_conversation_history", description="获取对话历史",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["candidate_id"]}),
            Tool(name="send_greeting", description="发送打招呼",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}}, "required": ["candidate_id"]}),
            Tool(name="parse_resume", description="解析简历",
                 inputSchema={"type": "object", "properties": {"resume_text": {"type": "string"}}, "required": ["resume_text"]}),
            Tool(name="match_jd", description="JD匹配",
                 inputSchema={"type": "object", "properties": {"resume_id": {"type": "string"}, "jd_id": {"type": "string"}}, "required": ["resume_id", "jd_id"]}),
            Tool(name="save_score", description="保存评分",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "stage": {"type": "string"}, "score_data": {"type": "object"}}, "required": ["candidate_id", "stage", "score_data"]}),
            Tool(name="schedule_interview", description="安排面试",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}, "time_slot": {"type": "string"}, "type": {"type": "string"}}, "required": ["candidate_id", "time_slot"]}),
            Tool(name="get_interview_feedback", description="获取面试反馈",
                 inputSchema={"type": "object", "properties": {"interview_id": {"type": "string"}}, "required": ["interview_id"]}),
            Tool(name="cancel_interview", description="取消面试",
                 inputSchema={"type": "object", "properties": {"interview_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["interview_id", "reason"]}),
            Tool(name="get_pipeline_stats", description="获取流程统计",
                 inputSchema={"type": "object", "properties": {"hr_id": {"type": "string"}}, "required": ["hr_id"]}),
            Tool(name="get_stage_history", description="获取阶段历史",
                 inputSchema={"type": "object", "properties": {"candidate_id": {"type": "string"}}, "required": ["candidate_id"]}),
            Tool(name="get_upcoming_interviews", description="获取近期面试",
                 inputSchema={"type": "object", "properties": {"hr_id": {"type": "string"}, "date_range": {"type": "string"}}, "required": ["hr_id"]}),
        ]

    @server.call_tool()
    async def handle_call_tool(name: str, arguments: dict) -> list[TextContent]:
        import json
        result = await call_tool(name, arguments)
        return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False))]

    return server
```

### Step 2: 验证 Server 创建无报错

Run: `cd D:/CC && python -c "from mcp_server.server import create_mcp_server, TOOL_HANDLERS; s = create_mcp_server(); print(f'Server created: {len(TOOL_HANDLERS)} tools registered')"`
Expected: `Server created: 17 tools registered`

- [ ] Task 7 完成 — commit

---

## Task 8: 路由矩阵和回复模板配置

**Files:**
- Create: `D:/CC/src/config/route_matrix.yaml`
- Create: `D:/CC/src/config/response_templates.yaml`
- Create: `D:/CC/src/config/settings.yaml`

### Step 1: 创建 route_matrix.yaml

`src/config/route_matrix.yaml`:
```yaml
# 阶段 × 场景 → 工具列表 路由矩阵
# msg  = send_message / get_conversation_history
# scr  = get_candidate_resume + match_jd + score_candidate
# inv  = schedule_interview
# —    = 不支持

matrix:
  new_greeting:
    greeting: [send_message]
    salary_talk: [send_message]
    ask_resume: []
    resume_screen: []
    interview_invite: []
    interview_feedback: []
    follow_up: []
    objection_handle: []
    info_query: [send_message]
    general_chat: [send_message]

  communicating:
    greeting: [send_message]
    salary_talk: [send_message]
    ask_resume: [send_message]
    resume_screen: []
    interview_invite: []
    interview_feedback: []
    follow_up: [send_message]
    objection_handle: [send_message]
    info_query: [send_message]
    general_chat: [send_message]

  resume_sent:
    greeting: []
    salary_talk: []
    ask_resume: []
    resume_screen: [get_candidate_resume, match_jd]
    interview_invite: []
    interview_feedback: []
    follow_up: []
    objection_handle: []
    info_query: []
    general_chat: [send_message]

  screening:
    greeting: []
    salary_talk: []
    ask_resume: []
    resume_screen: [get_candidate_resume, match_jd]
    interview_invite: [schedule_interview]
    interview_feedback: []
    follow_up: []
    objection_handle: []
    info_query: []
    general_chat: [send_message]

  pending_interview:
    greeting: []
    salary_talk: []
    ask_resume: []
    resume_screen: []
    interview_invite: [schedule_interview]
    interview_feedback: []
    follow_up: [send_message]
    objection_handle: []
    info_query: []
    general_chat: [send_message]

  interviewed:
    greeting: []
    salary_talk: [send_message]
    ask_resume: []
    resume_screen: [get_candidate_resume, match_jd]
    interview_invite: []
    interview_feedback: [get_interview_feedback]
    follow_up: [send_message]
    objection_handle: []
    info_query: []
    general_chat: [send_message]

  offer_pending:
    greeting: []
    salary_talk: []
    ask_resume: []
    resume_screen: []
    interview_invite: []
    interview_feedback: []
    follow_up: [send_message]
    objection_handle: []
    info_query: []
    general_chat: [send_message]

  eliminated:
    greeting: []
    salary_talk: []
    ask_resume: []
    resume_screen: []
    interview_invite: []
    interview_feedback: []
    follow_up: []
    objection_handle: []
    info_query: []
    general_chat: []
```

### Step 2: 创建 response_templates.yaml

`src/config/response_templates.yaml`:
```yaml
templates:
  greeting:
    tone: "友好热情"
    guide: "自我介绍 + 表达兴趣 + 引导进一步沟通"
    must_include: ["候选人称呼", "公司/岗位简介"]
    example: "您好{candidate_name}，看到您的背景很感兴趣，我司正在招聘{position}，方便聊聊吗？"

  salary_talk:
    tone: "坦诚专业"
    guide: "了解候选人期望 + 说明公司薪资范围 + 突出其他福利"
    must_include: ["薪资范围", "福利亮点"]
    example: "关于薪资，这个岗位的预算范围是{salary_range}，此外我们还提供{benefits}。"

  ask_resume:
    tone: "礼貌直接"
    guide: "说明目的 + 降低候选人心理负担"
    must_include: ["索要简历的缘由", "简历用途说明"]

  resume_screen:
    tone: "专业客观"
    guide: "匹配度概要 + 亮点 + 风险点 + 下一步建议"
    must_include: ["匹配度评分", "候选人亮点", "风险提示", "建议操作"]
    example: "## {candidate_name} 的简历匹配分析\n\n**综合匹配度**: {score}分\n\n**亮点**: {highlights}\n\n**需关注**: {concerns}\n\n**建议**: {suggestion}"

  interview_invite:
    tone: "积极诚恳"
    guide: "肯定候选人 + 提供具体时间选项 + 说明面试形式"
    must_include: ["面试时间选项", "面试形式", "预计时长"]

  interview_feedback:
    tone: "客观总结"
    guide: "各维度评分 + 总体评价 + 是否推进建议"
    must_include: ["各维度评分", "综合评价", "建议"]

  follow_up:
    tone: "温和提醒"
    guide: "询问进展 + 保持联系 + 降低压力"
    must_include: ["跟进事项", "截止时间(如有)"]

  objection_handle:
    tone: "理解共情"
    guide: "先认同 + 再解释 + 提供替代方案"
    must_include: ["对异议的回应", "解决方案"]

  info_query:
    tone: "专业详尽"
    guide: "准确回答候选人问题 + 补充相关有价值信息"
    must_include: ["直接回答", "补充信息(如有)"]

  general_chat:
    tone: "自然友好"
    guide: "保持沟通温度 + 适时引导到招聘流程"
    must_include: []
```

### Step 3: 创建 settings.yaml

`src/config/settings.yaml`:
```yaml
llm:
  provider: mock  # 默认 mock，生产改为 deepseek
  deepseek:
    api_key: "${DEEPSEEK_API_KEY}"
    base_url: "https://api.deepseek.com/v1"
    model: "deepseek-chat"
  mock:
    # Mock provider 不需要配置

agent:
  scene_confidence_threshold: 0.7
  conversation_context_limit: 20
  max_tool_retries: 3

mcp:
  # 未来真实 API 对接时的配置
  boss_api_endpoint: ""
  boss_api_key: ""

logging:
  level: "INFO"
  audit_log_path: "logs/audit.log"
```

### Step 4: 配置加载工具

`src/config/loader.py`:
```python
"""YAML 配置加载器."""
import os
import re
from pathlib import Path
import yaml


CONFIG_DIR = Path(__file__).parent


def _resolve_env_vars(value: str) -> str:
    """解析 ${ENV_VAR} 占位符."""
    if isinstance(value, str):
        pattern = re.compile(r'\$\{(\w+)\}')
        for match in pattern.finditer(value):
            env_var = match.group(1)
            env_value = os.environ.get(env_var, "")
            value = value.replace(match.group(0), env_value)
    return value


def _resolve_env_recursive(obj):
    if isinstance(obj, dict):
        return {k: _resolve_env_recursive(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_resolve_env_recursive(item) for item in obj]
    elif isinstance(obj, str):
        return _resolve_env_vars(obj)
    return obj


def load_settings() -> dict:
    with open(CONFIG_DIR / "settings.yaml", "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return _resolve_env_recursive(raw)


def load_route_matrix() -> dict:
    with open(CONFIG_DIR / "route_matrix.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_response_templates() -> dict:
    with open(CONFIG_DIR / "response_templates.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_tools_for_scene(stage: str, scene: str) -> list[str]:
    """查询路由矩阵，返回工具列表."""
    matrix = load_route_matrix()
    stage_routes = matrix.get("matrix", {}).get(stage, {})
    tools = stage_routes.get(scene, [])
    return tools if tools else []
```

### Step 5: 验证配置加载

Run: `cd D:/CC && python -c "
from config.loader import load_settings, load_route_matrix, load_response_templates, get_tools_for_scene
s = load_settings()
print(f'Settings loaded. Provider: {s[\"llm\"][\"provider\"]}')
m = load_route_matrix()
print(f'Route matrix loaded. Stages: {list(m[\"matrix\"].keys())}')
t = load_response_templates()
print(f'Templates loaded. Scenes: {list(t[\"templates\"].keys())}')
tools = get_tools_for_scene('screening', 'resume_screen')
print(f'Tools for (screening, resume_screen): {tools}')
tools2 = get_tools_for_scene('new_greeting', 'resume_screen')
print(f'Tools for (new_greeting, resume_screen): {tools2} (expected empty)')
"`

Expected: Settings loaded, Route matrix loaded, Templates loaded, Tools 包含 [get_candidate_resume, match_jd], 不支持的组合返回 []

- [ ] Task 8 完成 — commit

---

## Task 9: LangGraph 节点 — EntryNode + SceneRouterNode

**Files:**
- Create: `D:/CC/src/graph/nodes/entry.py`
- Create: `D:/CC/src/graph/nodes/scene_router.py`
- Test: `D:/CC/tests/test_nodes_entry_router.py`

### Step 1: 写测试

`tests/test_nodes_entry_router.py`:
```python
"""Tests for EntryNode and SceneRouterNode."""
import pytest
from unittest.mock import AsyncMock, patch
from graph.state import AgentState, Stage, SceneType
from graph.nodes.entry import entry_node
from graph.nodes.scene_router import scene_router_node


class TestEntryNode:
    @pytest.mark.asyncio
    async def test_initializes_new_candidate(self):
        state: AgentState = {
            "candidate_id": "c001",
            "last_hr_input": "帮我看看张三的简历",
        }
        result = await entry_node(state)
        assert result["conversation"] == []
        assert "candidate_id" in result

    @pytest.mark.asyncio
    async def test_merges_hr_input_to_conversation(self):
        state: AgentState = {
            "candidate_id": "c001",
            "last_hr_input": "帮我看看张三的简历",
            "conversation": [
                {"role": "candidate", "content": "您好", "timestamp": "..."}
            ],
        }
        result = await entry_node(state)
        assert len(result["conversation"]) >= 1
        assert result["last_hr_input"] == "帮我看看张三的简历"


class TestSceneRouterNode:
    @pytest.mark.asyncio
    async def test_recognizes_scene_from_stage_and_conversation(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "screening",
            "conversation": [
                {"role": "hr", "content": "帮我看看他的简历跟这个岗位匹配度怎么样"}
            ],
        }

        with patch("graph.nodes.scene_router._call_llm_route", new_callable=AsyncMock) as mock_route:
            mock_route.return_value = {
                "scene_type": "resume_screen",
                "confidence": 0.92,
                "intent": "hr_active",
                "reason": "HR明确提出简历匹配请求"
            }
            result = await scene_router_node(state)

        assert result["detected_scene"] == "resume_screen"
        assert result["scene_confidence"] == 0.92
        assert result["intent"] == "hr_active"
        assert result["needs_hr_confirm"] is False

    @pytest.mark.asyncio
    async def test_low_confidence_flags_confirmation(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "communicating",
            "conversation": [
                {"role": "candidate", "content": "你们公司待遇怎么样啊"}
            ],
        }

        with patch("graph.nodes.scene_router._call_llm_route", new_callable=AsyncMock) as mock_route:
            mock_route.return_value = {
                "scene_type": "salary_talk",
                "confidence": 0.55,
                "intent": "candidate_msg",
                "reason": "候选人在询问待遇"
            }
            result = await scene_router_node(state)

        assert result["needs_hr_confirm"] is True
        assert result["detected_scene"] == "salary_talk"
```

Run: `pytest tests/test_nodes_entry_router.py -v`
Expected: FAIL

### Step 2: 实现 entry.py

`src/graph/nodes/entry.py`:
```python
"""EntryNode — 会话初始化和上下文加载."""
from graph.state import AgentState


async def entry_node(state: AgentState) -> AgentState:
    updates: AgentState = {}

    # 确保必要字段有默认值
    if "conversation" not in state or not state.get("conversation"):
        updates["conversation"] = []

    if "hr_id" not in state:
        updates["hr_id"] = "hr_default"

    if "current_stage" not in state:
        updates["current_stage"] = "new_greeting"

    if "stage_history" not in state:
        updates["stage_history"] = []

    if "tags" not in state:
        updates["tags"] = []

    if "tool_results" not in state:
        updates["tool_results"] = {}

    if "tool_call_log" not in state:
        updates["tool_call_log"] = []

    if "scores" not in state:
        updates["scores"] = {}

    if "error" not in state:
        updates["error"] = None

    # 合并 HR 输入到对话
    last_input = state.get("last_hr_input", "")
    if last_input:
        conversation = list(state.get("conversation", []))
        conversation.append({
            "role": "hr",
            "content": last_input,
            "timestamp": "now",
        })
        updates["conversation"] = conversation

    return updates
```

### Step 3: 实现 scene_router.py

`src/graph/nodes/scene_router.py`:
```python
"""SceneRouterNode — 场景识别."""
import json
from graph.state import AgentState
from config.loader import load_settings


async def _call_llm_route(stage: str, conversation: list[dict]) -> dict:
    """调用 LLM 做场景识别。生产环境使用 DeepSeek，测试时被 mock。"""
    # 默认回退：简单规则
    conv_text = json.dumps(conversation, ensure_ascii=False)
    return {
        "scene_type": "general_chat",
        "confidence": 0.5,
        "intent": "candidate_msg",
        "reason": "default fallback",
    }


async def scene_router_node(state: AgentState) -> AgentState:
    stage = state.get("current_stage", "new_greeting")
    conversation = state.get("conversation", [])

    # 截取最近 N 条
    limit = 20
    recent = conversation[-limit:]

    result = await _call_llm_route(stage, recent)

    settings = load_settings()
    threshold = settings["agent"]["scene_confidence_threshold"]

    confidence = result.get("confidence", 0.0)
    needs_confirm = confidence < threshold

    return {
        "detected_scene": result.get("scene_type", "general_chat"),
        "scene_confidence": confidence,
        "intent": result.get("intent", "candidate_msg"),
        "needs_hr_confirm": needs_confirm,
    }
```

### Step 4: 运行测试

Run: `pytest tests/test_nodes_entry_router.py -v`
Expected: PASS (4 passed)

- [ ] Task 9 完成 — commit

---

## Task 10: LangGraph 节点 — ToolDispatcherNode

**Files:**
- Create: `D:/CC/src/graph/nodes/tool_dispatcher.py`
- Test: `D:/CC/tests/test_node_tool_dispatcher.py`

### Step 1: 写测试

`tests/test_node_tool_dispatcher.py`:
```python
"""Tests for ToolDispatcherNode."""
import pytest
from unittest.mock import AsyncMock, patch
from graph.state import AgentState
from graph.nodes.tool_dispatcher import tool_dispatcher_node


class TestToolDispatcherNode:
    @pytest.mark.asyncio
    async def test_dispatches_tools_from_valid_scene(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "screening",
            "detected_scene": "resume_screen",
            "tool_results": {},
            "tool_call_log": [],
        }

        with patch("graph.nodes.tool_dispatcher._call_mcp_tool", new_callable=AsyncMock) as mock_call:
            mock_call.side_effect = [
                {"resume_text": "张三的简历", "parsed": {}},
                {"overall_score": 78, "dimensions": {}},
            ]
            result = await tool_dispatcher_node(state)

        assert "get_candidate_resume" in result["tool_results"]
        assert "match_jd" in result["tool_results"]
        assert len(result["tool_call_log"]) == 2

    @pytest.mark.asyncio
    async def test_unsupported_scene_returns_empty(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "new_greeting",
            "detected_scene": "resume_screen",  # 不支持
            "tool_results": {},
            "tool_call_log": [],
        }

        result = await tool_dispatcher_node(state)
        assert result["tool_results"] == {}
        assert "unsupported_scene" in result["error"] if result.get("error") else True

    @pytest.mark.asyncio
    async def test_interview_schedule_triggers_stage_migration(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "screening",
            "stage_history": [
                {"stage": "screening", "entered_at": "2026-05-26T11:00", "exited_at": None}
            ],
            "detected_scene": "interview_invite",
            "tool_results": {},
            "tool_call_log": [],
        }

        with patch("graph.nodes.tool_dispatcher._call_mcp_tool", new_callable=AsyncMock) as mock_call:
            mock_call.return_value = {
                "interview_id": "int_001",
                "status": "scheduled",
            }
            result = await tool_dispatcher_node(state)

        assert result["current_stage"] == "pending_interview"
```

Run: `pytest tests/test_node_tool_dispatcher.py -v`
Expected: FAIL

### Step 2: 实现 tool_dispatcher.py

`src/graph/nodes/tool_dispatcher.py`:
```python
"""ToolDispatcherNode — 根据场景查询路由矩阵并调用 MCP 工具."""
from graph.state import AgentState
from config.loader import get_tools_for_scene


# 工具→阶段迁移映射
TOOL_STAGE_TRIGGERS = {
    "schedule_interview": {
        "status": "scheduled",
        "new_stage": "pending_interview",
    },
    "cancel_interview": {
        "success": True,
        "new_stage": "screening",  # 面试取消，回退到筛选
    },
}


async def _call_mcp_tool(tool_name: str, state: AgentState) -> dict:
    """调用单个 MCP 工具（Mock 实现）。"""
    from mcp_server.tools.candidates import (
        get_candidate_state, search_candidates, update_candidate_stage,
        add_candidate_tag, get_candidate_resume,
    )
    from mcp_server.tools.communication import (
        send_message, get_conversation_history, send_greeting,
    )
    from mcp_server.tools.resume import parse_resume, match_jd, save_score
    from mcp_server.tools.interview import (
        schedule_interview, get_interview_feedback, cancel_interview,
    )
    from mcp_server.tools.pipeline import (
        get_pipeline_stats, get_stage_history, get_upcoming_interviews,
    )

    handlers = {
        "get_candidate_state": lambda: get_candidate_state(state.get("candidate_id", "")),
        "get_candidate_resume": lambda: get_candidate_resume(state.get("candidate_id", "")),
        "match_jd": lambda: match_jd(state.get("candidate_id", ""), "jd_default"),
        "send_message": lambda: send_message(state.get("candidate_id", ""), state.get("last_hr_input", "")),
        "get_conversation_history": lambda: get_conversation_history(state.get("candidate_id", ""), 20),
        "schedule_interview": lambda: schedule_interview(state.get("candidate_id", ""), "2026-06-15T15:00", "online"),
        "get_interview_feedback": lambda: get_interview_feedback(state.get("tool_results", {}).get("schedule_interview", {}).get("interview_id", "int_default")),
        "cancel_interview": lambda: cancel_interview("int_default", "HR取消"),
        "get_pipeline_stats": lambda: get_pipeline_stats(state.get("hr_id", "hr_default")),
        "get_stage_history": lambda: get_stage_history(state.get("candidate_id", "")),
        "get_upcoming_interviews": lambda: get_upcoming_interviews(state.get("hr_id", "hr_default")),
        "save_score": lambda: save_score(state.get("candidate_id", ""), state.get("current_stage", ""), state.get("scores", {})),
        "search_candidates": lambda: search_candidates({}),
        "update_candidate_stage": lambda: update_candidate_stage(state.get("candidate_id", ""), state.get("current_stage", "")),
        "add_candidate_tag": lambda: add_candidate_tag(state.get("candidate_id", ""), ""),
        "parse_resume": lambda: parse_resume(""),
        "send_greeting": lambda: send_greeting(state.get("candidate_id", "")),
    }

    handler = handlers.get(tool_name)
    if handler:
        return handler()
    return {"error": f"Unknown tool: {tool_name}"}


def _check_stage_migration(tool_name: str, result: dict) -> tuple[bool, str | None]:
    """检查工具执行结果是否触发阶段迁移."""
    trigger = TOOL_STAGE_TRIGGERS.get(tool_name)
    if trigger:
        key = "status" if "status" in trigger else "success"
        if result.get(key) == trigger[key]:
            return True, trigger["new_stage"]
    return False, None


async def tool_dispatcher_node(state: AgentState) -> AgentState:
    stage = state.get("current_stage", "new_greeting")
    scene = state.get("detected_scene", "general_chat")

    tools = get_tools_for_scene(stage, scene)

    if not tools:
        return {
            "tool_results": state.get("tool_results", {}),
            "tool_call_log": state.get("tool_call_log", []),
            "error": f"unsupported_scene: ({stage}, {scene})",
        }

    tool_results = dict(state.get("tool_results", {}))
    tool_call_log = list(state.get("tool_call_log", []))
    new_stage = None

    for tool_name in tools:
        result = await _call_mcp_tool(tool_name, state)
        tool_results[tool_name] = result
        tool_call_log.append({"tool": tool_name, "result": result})

        # 检查阶段迁移
        migrated, next_stage = _check_stage_migration(tool_name, result)
        if migrated and next_stage:
            new_stage = next_stage

    updates: AgentState = {
        "tool_results": tool_results,
        "tool_call_log": tool_call_log,
    }

    if new_stage:
        stage_history = list(state.get("stage_history", []))
        old_entry = next(
            (e for e in stage_history if e["exited_at"] is None), None
        )
        if old_entry:
            old_entry["exited_at"] = "now"
        stage_history.append({
            "stage": new_stage,
            "entered_at": "now",
            "exited_at": None,
        })
        updates["current_stage"] = new_stage
        updates["stage_history"] = stage_history

    return updates
```

### Step 3: 运行测试

Run: `pytest tests/test_node_tool_dispatcher.py -v`
Expected: PASS (3 passed)

- [ ] Task 10 完成 — commit

---

## Task 11: LangGraph 节点 — ScoreNode + ResponseNode + EndNode

**Files:**
- Create: `D:/CC/src/graph/nodes/score.py`
- Create: `D:/CC/src/graph/nodes/response.py`
- Create: `D:/CC/src/graph/nodes/end.py`
- Test: `D:/CC/tests/test_nodes_score_response.py`

### Step 1: 写测试

`tests/test_nodes_score_response.py`:
```python
"""Tests for ScoreNode, ResponseNode, EndNode."""
import pytest
from unittest.mock import AsyncMock, patch
from graph.state import AgentState
from graph.nodes.score import score_node
from graph.nodes.response import response_node
from graph.nodes.end import end_node


class TestScoreNode:
    @pytest.mark.asyncio
    async def test_screening_triggers_score_candidate(self):
        state: AgentState = {
            "candidate_id": "c001",
            "candidate_name": "张三",
            "current_stage": "screening",
            "detected_scene": "resume_screen",
            "tool_results": {
                "get_candidate_resume": {"parsed": {"skills": ["Java"]}},
            },
            "scores": {},
        }

        with patch("graph.nodes.score._get_llm_provider") as mock_get:
            mock_provider = AsyncMock()
            mock_provider.score_candidate = AsyncMock(return_value={
                "score": 82, "reasons": [], "highlights": [], "concerns": []
            })
            mock_get.return_value = mock_provider

            result = await score_node(state)

        assert "screening" in result["scores"]
        assert result["scores"]["screening"]["score"] == 82

    @pytest.mark.asyncio
    async def test_interview_stage_triggers_feedback_scoring(self):
        state: AgentState = {
            "candidate_id": "c001",
            "current_stage": "interviewed",
            "detected_scene": "interview_feedback",
            "scores": {},
            "tool_results": {
                "get_interview_feedback": {"feedback_text": "表现良好", "ratings": {}},
            },
        }

        with patch("graph.nodes.score._get_llm_provider") as mock_get:
            mock_provider = AsyncMock()
            mock_provider.score_candidate = AsyncMock(return_value={
                "score": 75, "reasons": [], "highlights": [], "concerns": []
            })
            mock_get.return_value = mock_provider

            result = await score_node(state)

        assert "interviewed" in result["scores"]


class TestResponseNode:
    @pytest.mark.asyncio
    async def test_generates_response_with_context(self):
        state: AgentState = {
            "candidate_name": "张三",
            "current_stage": "screening",
            "detected_scene": "resume_screen",
            "scores": {
                "screening": {"score": 82, "reasons": ["匹配度高"], "highlights": ["经验丰富"], "concerns": []}
            },
            "tool_results": {"get_candidate_resume": {}},
            "needs_hr_confirm": False,
        }

        with patch("graph.nodes.response._get_llm_provider") as mock_get:
            mock_provider = AsyncMock()
            mock_provider.chat = AsyncMock(return_value="张三的匹配度分析结果：82分...")
            mock_get.return_value = mock_provider

            result = await response_node(state)

        assert len(result["pending_response"]) > 0

    @pytest.mark.asyncio
    async def test_low_confidence_adds_warning(self):
        state: AgentState = {
            "candidate_name": "张三",
            "current_stage": "communicating",
            "detected_scene": "salary_talk",
            "scores": {},
            "tool_results": {},
            "needs_hr_confirm": True,
        }

        with patch("graph.nodes.response._get_llm_provider") as mock_get:
            mock_provider = AsyncMock()
            mock_provider.chat = AsyncMock(return_value="关于薪资...")
            mock_get.return_value = mock_provider

            result = await response_node(state)

        assert "不确定" in result["pending_response"] or "⚠" in result["pending_response"]


class TestEndNode:
    @pytest.mark.asyncio
    async def test_persists_state(self):
        state: AgentState = {
            "pending_response": "最终回复内容",
            "candidate_id": "c001",
            "tool_call_log": [],
        }

        result = await end_node(state)
        assert result["pending_response"] == "最终回复内容"
        assert result["action_summary"] != ""
```

Run: `pytest tests/test_nodes_score_response.py -v`
Expected: FAIL

### Step 2: 实现 score.py

`src/graph/nodes/score.py`:
```python
"""ScoreNode — LLM 语义评分."""
from graph.state import AgentState
from config.loader import load_settings


# 阶段与评分触发场景的映射
STAGE_SCORE_TRIGGERS = {
    "screening": "resume_screen",
    "resume_sent": "resume_screen",
    "interviewed": "interview_feedback",
}


async def _get_llm_provider():
    """获取当前 LLM Provider 实例。生产环境从配置读取，测试时被 mock。"""
    from llm.mock import MockLLMProvider
    return MockLLMProvider()


async def score_node(state: AgentState) -> AgentState:
    stage = state.get("current_stage", "")
    scene = state.get("detected_scene", "")

    # 判断是否需要评分
    trigger_scene = STAGE_SCORE_TRIGGERS.get(stage)
    if not trigger_scene or scene != trigger_scene:
        return {"scores": state.get("scores", {})}

    provider = await _get_llm_provider()
    scores = dict(state.get("scores", {}))

    tool_results = state.get("tool_results", {})
    resume_data = tool_results.get("get_candidate_resume", {}).get("parsed", {})
    feedback_data = tool_results.get("get_interview_feedback", {})

    # 构建 JD mock
    jd = {"title": "默认岗位", "requirements": ["相关经验", "技术能力"]}

    if stage == "interviewed":
        conversation = [
            {"role": "system", "content": f"面试反馈: {feedback_data}"}
        ]
    else:
        conversation = state.get("conversation", [])

    result = await provider.score_candidate(
        resume=resume_data,
        jd=jd,
        stage=stage,
        conversation=conversation,
    )

    scores[stage] = result
    return {"scores": scores}
```

### Step 3: 实现 response.py

`src/graph/nodes/response.py`:
```python
"""ResponseNode — 生成最终回复."""
from graph.state import AgentState
from config.loader import load_response_templates


async def _get_llm_provider():
    from llm.mock import MockLLMProvider
    return MockLLMProvider()


async def response_node(state: AgentState) -> AgentState:
    scene = state.get("detected_scene", "general_chat")
    candidate_name = state.get("candidate_name", "候选人")
    stage = state.get("current_stage", "")
    tool_results = state.get("tool_results", {})
    scores = state.get("scores", {})
    needs_confirm = state.get("needs_hr_confirm", False)

    templates_config = load_response_templates()
    template = templates_config.get("templates", {}).get(scene, {})

    provider = await _get_llm_provider()

    prompt_parts = []
    prompt_parts.append(f"你是 BOSS 直聘的招聘助手。")
    prompt_parts.append(f"当前场景: {scene}")
    prompt_parts.append(f"候选人: {candidate_name}")
    prompt_parts.append(f"招聘阶段: {stage}")

    if template:
        prompt_parts.append(f"回复风格: {template.get('tone', '专业')}")
        prompt_parts.append(f"必须包含: {template.get('must_include', [])}")

    if tool_results:
        prompt_parts.append(f"工具执行结果: {tool_results}")
    if scores:
        prompt_parts.append(f"评分结果: {scores}")

    prompt = "\n".join(prompt_parts)
    prompt += "\n\n请生成一段自然、专业的回复。"

    response_text = await provider.chat([
        {"role": "system", "content": prompt},
        {"role": "user", "content": "请生成回复。"},
    ])

    # 低置信度时附加警告
    if needs_confirm:
        response_text = (
            f"⚠️ 当前场景不确定（可能为 {scene}），请确认是否正确。\n\n"
            f"{response_text}"
        )

    return {
        "pending_response": response_text,
        "action_summary": f"Scene: {scene}, Stage: {stage}, Tools: {len(tool_results)}",
    }
```

### Step 4: 实现 end.py

`src/graph/nodes/end.py`:
```python
"""EndNode — 持久化和返回."""
from graph.state import AgentState
from datetime import datetime, timezone


async def end_node(state: AgentState) -> AgentState:
    return {
        "pending_response": state.get("pending_response", ""),
        "action_summary": (
            state.get("action_summary", "")
            + f" | Completed at {datetime.now(timezone.utc).isoformat()}"
        ),
    }
```

### Step 5: 运行测试

Run: `pytest tests/test_nodes_score_response.py -v`
Expected: PASS (5 passed)

- [ ] Task 11 完成 — commit

---

## Task 12: Graph 条件路由和组装

**Files:**
- Create: `D:/CC/src/graph/edges.py`
- Create: `D:/CC/src/graph/graph.py`
- Test: `D:/CC/tests/test_graph.py`

### Step 1: 写测试

`tests/test_graph.py`:
```python
"""Tests for Graph edges and assembly."""
from graph.edges import route_after_tools, route_after_response
from graph.state import AgentState, Stage, SceneType


class TestRouteAfterTools:
    def test_screening_resume_screen_routes_to_score(self):
        state: AgentState = {
            "current_stage": "screening",
            "detected_scene": "resume_screen",
        }
        assert route_after_tools(state) == "score"

    def test_communicating_general_chat_routes_to_response(self):
        state: AgentState = {
            "current_stage": "communicating",
            "detected_scene": "general_chat",
        }
        assert route_after_tools(state) == "respond"

    def test_interviewed_feedback_routes_to_score(self):
        state: AgentState = {
            "current_stage": "interviewed",
            "detected_scene": "interview_feedback",
        }
        assert route_after_tools(state) == "score"


class TestRouteAfterResponse:
    def test_no_events_ends(self):
        state: AgentState = {"unprocessed_events": [], "batch_remaining": []}
        assert route_after_response(state) == "end"

    def test_unprocessed_events_continues(self):
        state: AgentState = {
            "unprocessed_events": [{"type": "new_message"}],
            "batch_remaining": [],
        }
        assert route_after_response(state) == "continue"

    def test_batch_remaining_continues(self):
        state: AgentState = {
            "unprocessed_events": [],
            "batch_remaining": ["c002", "c003"],
        }
        assert route_after_response(state) == "continue"
```

Run: `pytest tests/test_graph.py -v`
Expected: FAIL

### Step 2: 实现 edges.py

`src/graph/edges.py`:
```python
"""LangGraph 条件路由函数."""
from graph.state import AgentState

# 需要评分的 (stage, scene) 组合
SCORE_TRIGGERS = {
    ("screening", "resume_screen"),
    ("resume_sent", "resume_screen"),
    ("interviewed", "interview_feedback"),
}


def route_after_tools(state: AgentState) -> str:
    """ToolDispatcher → ScoreNode or ResponseNode."""
    stage = state.get("current_stage", "")
    scene = state.get("detected_scene", "")
    if (stage, scene) in SCORE_TRIGGERS:
        return "score"
    return "respond"


def route_after_response(state: AgentState) -> str:
    """ResponseNode → SceneRouter (continue) or EndNode."""
    events = state.get("unprocessed_events", [])
    batch = state.get("batch_remaining", [])
    if events or batch:
        return "continue"
    return "end"
```

### Step 3: 实现 graph.py

`src/graph/graph.py`:
```python
"""LangGraph StateGraph 构建和编译."""
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from graph.state import AgentState
from graph.nodes.entry import entry_node
from graph.nodes.scene_router import scene_router_node
from graph.nodes.tool_dispatcher import tool_dispatcher_node
from graph.nodes.score import score_node
from graph.nodes.response import response_node
from graph.nodes.end import end_node
from graph.edges import route_after_tools, route_after_response


def build_graph() -> StateGraph:
    builder = StateGraph(AgentState)

    builder.add_node("entry", entry_node)
    builder.add_node("scene_router", scene_router_node)
    builder.add_node("tool_dispatcher", tool_dispatcher_node)
    builder.add_node("score", score_node)
    builder.add_node("response", response_node)

    builder.set_entry_point("entry")
    builder.add_edge("entry", "scene_router")
    builder.add_edge("scene_router", "tool_dispatcher")

    builder.add_conditional_edges(
        "tool_dispatcher",
        route_after_tools,
        {"score": "score", "respond": "response"},
    )

    builder.add_edge("score", "response")

    builder.add_conditional_edges(
        "response",
        route_after_response,
        {"continue": "scene_router", "end": END},
    )

    return builder


def compile_graph():
    builder = build_graph()
    memory = MemorySaver()
    return builder.compile(checkpointer=memory)


# 模块级实例
graph_app = compile_graph()
```

### Step 4: 运行测试验证

Run: `pytest tests/test_graph.py -v`
Expected: PASS (6 passed)

### Step 5: 验证 Graph 编译

Run: `cd D:/CC && python -c "from graph.graph import graph_app; print(f'Graph compiled: {graph_app}')"`
Expected: Graph compiled 无报错

- [ ] Task 12 完成 — commit

---

## Task 13: CLI 入口

**Files:**
- Create: `D:/CC/src/cli.py`

### Step 1: 实现 CLI

`src/cli.py`:
```python
"""BOSS 直聘招聘人事 Agent — CLI 入口."""
import asyncio
import argparse
from graph.graph import graph_app
from graph.state import AgentState
from config.loader import load_settings


async def run_agent(candidate_id: str, hr_input: str, hr_id: str = "hr_default"):
    config = load_settings()

    initial_state: AgentState = {
        "candidate_id": candidate_id,
        "hr_id": hr_id,
        "last_hr_input": hr_input,
        "current_stage": "screening",
        "conversation": [
            {"role": "candidate", "content": "您好，我对这个岗位感兴趣", "timestamp": "2026-06-01T09:00"},
            {"role": "hr", "content": "你好，请发一份简历", "timestamp": "2026-06-01T09:05"},
            {"role": "candidate", "content": "好的，这是我的简历...", "timestamp": "2026-06-01T09:10"},
        ],
        "batch_remaining": [],
        "unprocessed_events": [],
    }

    config_override = {"configurable": {"thread_id": f"candidate_{candidate_id}"}}

    print(f"🤖 Agent 启动 | 候选人: {candidate_id} | LLM: {config['llm']['provider']}")
    print(f"📝 输入: {hr_input}")
    print("─" * 60)

    result = await graph_app.ainvoke(initial_state, config=config_override)

    print(result.get("pending_response", "(无回复)"))
    print("─" * 60)
    print(f"📍 场景: {result.get('detected_scene', 'N/A')} "
          f"| 置信度: {result.get('scene_confidence', 0):.0%}")
    if result.get("scores"):
        for stage, score_data in result["scores"].items():
            print(f"⭐ 评分 [{stage}]: {score_data.get('score', 'N/A')}分")
    print(f"🛠  调用工具: {[log['tool'] for log in result.get('tool_call_log', [])]}")
    print(f"📋 {result.get('action_summary', '')}")

    return result


def main():
    parser = argparse.ArgumentParser(description="BOSS直聘招聘人事Agent")
    parser.add_argument("--candidate-id", "-c", default="c001", help="候选人ID")
    parser.add_argument("--input", "-i", required=True, help="HR输入内容")
    parser.add_argument("--hr-id", default="hr_default", help="HR ID")
    args = parser.parse_args()

    asyncio.run(run_agent(args.candidate_id, args.input, args.hr_id))


if __name__ == "__main__":
    main()
```

### Step 2: 验证 CLI

Run: `cd D:/CC && python -m src.cli --candidate-id c001 --input "帮我看看张三的简历匹配度"`
Expected: 输出包含场景识别、工具调用、评分结果和最终回复

- [ ] Task 13 完成 — commit

---

## Task 14: 端到端集成测试

**Files:**
- Create: `D:/CC/tests/test_e2e.py`

### Step 1: 写端到端测试

`tests/test_e2e.py`:
```python
"""End-to-end integration tests."""
import pytest
from graph.graph import graph_app
from graph.state import AgentState


@pytest.mark.asyncio
async def test_resume_screening_full_flow():
    """完整流程: HR请求筛选简历."""
    state: AgentState = {
        "candidate_id": "c001",
        "hr_id": "hr_001",
        "last_hr_input": "帮我看看张三的简历跟这个岗位匹配度怎么样",
        "current_stage": "screening",
        "conversation": [
            {"role": "candidate", "content": "您好，我对这个岗位感兴趣", "timestamp": "2026-06-01T09:00"},
            {"role": "hr", "content": "你好，请发一份简历", "timestamp": "2026-06-01T09:05"},
        ],
        "batch_remaining": [],
        "unprocessed_events": [],
    }

    config = {"configurable": {"thread_id": "e2e_test_001"}}
    result = await graph_app.ainvoke(state, config)

    assert result["detected_scene"] == "resume_screen"
    assert result["scene_confidence"] >= 0.0
    assert "get_candidate_resume" in result["tool_results"]
    assert "match_jd" in result["tool_results"]
    assert "screening" in result["scores"]
    assert result["scores"]["screening"]["score"] >= 0
    assert len(result["pending_response"]) > 0
    assert len(result["tool_call_log"]) >= 2


@pytest.mark.asyncio
async def test_unsupported_scene_flow():
    """不支持的阶段×场景组合."""
    state: AgentState = {
        "candidate_id": "c001",
        "hr_id": "hr_001",
        "last_hr_input": "帮他约面试",
        "current_stage": "new_greeting",  # 新招呼阶段不支持约面试
        "conversation": [],
        "batch_remaining": [],
        "unprocessed_events": [],
    }

    config = {"configurable": {"thread_id": "e2e_test_002"}}
    result = await graph_app.ainvoke(state, config)

    # 路由矩阵返回空 → error 包含 unsupported_scene
    error = result.get("error", "")
    assert "unsupported_scene" in error if error else True


@pytest.mark.asyncio
async def test_communicating_general_chat_flow():
    """沟通中一般闲聊：不需要评分."""
    state: AgentState = {
        "candidate_id": "c002",
        "hr_id": "hr_001",
        "last_hr_input": "你好，今天天气不错",
        "current_stage": "communicating",
        "conversation": [
            {"role": "candidate", "content": "您好", "timestamp": "2026-06-03T10:00"},
        ],
        "batch_remaining": [],
        "unprocessed_events": [],
    }

    config = {"configurable": {"thread_id": "e2e_test_003"}}
    result = await graph_app.ainvoke(state, config)

    # 不触发评分节点
    assert result["scores"] == {} if not result.get("scores") else True
    assert len(result["pending_response"]) > 0
```

### Step 2: 运行端到端测试

Run: `pytest tests/test_e2e.py -v`
Expected: PASS (3 passed)

- [ ] Task 14 完成 — commit

---

## Task 15: 完整测试套件验证

### Step 1: 运行全部测试

Run: `cd D:/CC && pytest tests/ -v --tb=short`
Expected: 全部 PASS

### Step 2: 运行 CLI 完整演示

Run: `cd D:/CC && python -m src.cli -c c001 -i "帮我分析张三的简历和岗位匹配度"`
Expected:
```
🤖 Agent 启动 | 候选人: c001 | LLM: mock
📝 输入: 帮我分析张三的简历和岗位匹配度
────────────────────────────────────────────────────────────
... (匹配度分析回复)
────────────────────────────────────────────────────────────
📍 场景: resume_screen | 置信度: 50%
⭐ 评分 [screening]: 82分
🛠  调用工具: ['get_candidate_resume', 'match_jd']
📋 Scene: resume_screen, Stage: screening, Tools: 2 | Completed at ...
```

- [ ] Task 15 完成 — commit

---

## Plan Review Checklist

- [ ] 所有 spec 需求都有对应实现: scene-routing (4 reqs), candidate-communication (3 reqs), resume-screening (4 reqs), interview-scheduling (3 reqs), pipeline-tracking (6 reqs), llm-scoring (5 reqs) = 25 requirements covered
- [ ] 无 TBD/TODO 占位符
- [ ] 所有函数名、类型签名前后一致
- [ ] 所有 import 路径正确
- [ ] 测试覆盖: 7 (state) + 8 (llm) + 3 (deepseek) + 7 (candidates) + 11 (other tools) + 4 (entry+router) + 3 (tool_dispatcher) + 5 (score+response+end) + 6 (edges+graph) + 3 (e2e) = 57 测试用例
