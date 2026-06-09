"""Tests for LLM Provider layer."""
import pytest
from llm.base import ILLMProvider
from llm.mock import MockLLMProvider
from llm.factory import LLMProviderFactory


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
            stage="resume_screening",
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

    @pytest.mark.asyncio
    async def test_route_scene_returns_structured(self, provider):
        result = await provider.route_scene(
            stage="resume_screening",
            conversation=[
                {"role": "hr", "content": "帮我分析简历匹配度"},
            ]
        )
        assert "scene_type" in result
        assert "confidence" in result
        assert "intent" in result
        assert "reason" in result
        assert 0 <= result["confidence"] <= 1

    @pytest.mark.asyncio
    async def test_route_scene_defaults_to_general_chat(self, provider):
        """非特定阶段应返回 general_chat."""
        result = await provider.route_scene(
            stage="unknown_stage",
            conversation=[]
        )
        assert result["scene_type"] == "general_chat"
        assert result["confidence"] == 0.5

    @pytest.mark.asyncio
    async def test_generate_response_returns_string(self, provider):
        result = await provider.generate_response(
            scene="resume_screen",
            candidate_name="张三",
            stage="resume_screening",
            tool_results={"get_candidate_resume": {}},
            scores={"resume_screening": {"score": 82}},
            template="{}"
        )
        assert isinstance(result, str)
        assert len(result) > 0


class TestLLMProviderFactory:
    def test_factory_has_mock_registered(self):
        providers = LLMProviderFactory.list_providers()
        assert "mock" in providers

    def test_create_mock_returns_provider(self):
        provider = LLMProviderFactory.create("mock", {})
        assert isinstance(provider, MockLLMProvider)

    def test_create_unknown_provider_raises(self):
        with pytest.raises(ValueError, match="Unknown provider"):
            LLMProviderFactory.create("unknown_provider_xyz", {})

    def test_list_providers(self):
        providers = LLMProviderFactory.list_providers()
        assert "mock" in providers
