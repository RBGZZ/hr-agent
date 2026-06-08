"""统一的 LLM Provider 获取 — 按 settings.yaml 配置动态选择."""
from config.loader import load_settings
from llm.factory import LLMProviderFactory


_provider_instance = None


def get_llm_provider():
    """获取当前配置的 LLM Provider 实例（单例）."""
    global _provider_instance
    if _provider_instance is not None:
        return _provider_instance

    settings = load_settings()
    llm_config = settings["llm"]
    provider_name = llm_config["provider"]
    provider_config = llm_config.get(provider_name, {})

    _provider_instance = LLMProviderFactory.create(provider_name, provider_config)
    return _provider_instance


def reset_provider():
    """重置 Provider 单例（测试用）."""
    global _provider_instance
    _provider_instance = None
