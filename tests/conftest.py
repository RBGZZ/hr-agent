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
