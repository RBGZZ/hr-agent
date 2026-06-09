import pytest
import sys
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).parent))  # tests/ for judge, test_data imports

# Load .env for API key access in tests
from dotenv import load_dotenv
env_path = Path(__file__).parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    load_dotenv()


@pytest.fixture
def caplog_debug(caplog):
    """pytest caplog fixture with DEBUG level for log assertions."""
    caplog.set_level(logging.DEBUG)
    return caplog


@pytest.fixture(autouse=True)
def _reset_logging():
    """每个测试前重置日志状态."""
    from config.logging_setup import _logger_cache
    _logger_cache.clear()
    root = logging.getLogger()
    if root.handlers:
        root.handlers.clear()
    yield


# ── Live test fixtures ──

@pytest.fixture
def deepseek_provider():
    """DeepSeek provider for live API tests (skip if no API key)."""
    import os
    if not os.getenv("DEEPSEEK_API_KEY"):
        pytest.skip("DEEPSEEK_API_KEY not set")
    from llm.deepseek import DeepSeekProvider
    return DeepSeekProvider(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url="https://api.deepseek.com/v1",
        model="deepseek-chat",
    )


@pytest.fixture
def judge_provider():
    """Judge provider for response evaluation (skip if no API key)."""
    import os
    if not os.getenv("DEEPSEEK_API_KEY"):
        pytest.skip("DEEPSEEK_API_KEY not set")
    from judge.deepseek_judge import DeepSeekJudge
    return DeepSeekJudge()
