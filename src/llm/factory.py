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


# 内置 Provider 注册
from llm.mock import MockLLMProvider
LLMProviderFactory.register("mock", MockLLMProvider)

# 主动导入 DeepSeek 确保注册（deepseek.py 底部有 register 调用）
try:
    from llm.deepseek import DeepSeekProvider
    LLMProviderFactory.register("deepseek", DeepSeekProvider)
except ImportError:
    pass
