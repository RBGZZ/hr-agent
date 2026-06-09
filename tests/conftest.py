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


@pytest.fixture(autouse=True)
def _reset_store():
    """Fresh CandidateStore per test — store is the source of truth, so isolate it."""
    import tools.datastore as ds
    ds._store = None
    yield
    ds._store = None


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
    """Judge provider — defaults to Qwen, fallback to env JUDGE_PROVIDER."""
    import os
    provider = os.getenv("JUDGE_PROVIDER", "qwen")
    if provider == "qwen":
        if not os.getenv("QWEN_API_KEY"):
            pytest.skip("QWEN_API_KEY not set")
        from judge.qwen_judge import QwenJudge
        return QwenJudge()
    elif provider == "deepseek":
        if not os.getenv("DEEPSEEK_API_KEY"):
            pytest.skip("DEEPSEEK_API_KEY not set")
        from judge.deepseek_judge import DeepSeekJudge
        return DeepSeekJudge()
    else:
        pytest.skip(f"Unknown JUDGE_PROVIDER: {provider}")


# ── Snapshot helpers ──

import json
import datetime

SNAPSHOTS_DIR = Path(__file__).parent / "test_data" / "snapshots"


def save_snapshot(method: str, test_id: str, output: dict,
                  input_hash: str = "", model: str = "",
                  judge_verdict: dict | None = None):
    """Save LLM output as a JSON snapshot."""
    snap_dir = SNAPSHOTS_DIR / method
    snap_dir.mkdir(parents=True, exist_ok=True)
    snap = {
        "test_id": test_id,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "model": model,
        "input_hash": input_hash,
        "output": output,
    }
    if judge_verdict:
        snap["judge_verdict"] = judge_verdict
    filepath = snap_dir / f"{test_id}.json"
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)


def load_snapshot(method: str, test_id: str) -> dict | None:
    """Load existing snapshot if it exists."""
    filepath = SNAPSHOTS_DIR / method / f"{test_id}.json"
    if not filepath.exists():
        return None
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def compare_snapshots(old: dict, new: dict) -> dict:
    """Compare two snapshot outputs. Returns diff dict."""
    diffs = {}
    all_keys = set(old.keys()) | set(new.keys())
    for key in all_keys:
        old_val = old.get(key)
        new_val = new.get(key)
        if type(old_val) != type(new_val):
            diffs[key] = {"type_change": f"{type(old_val).__name__} -> {type(new_val).__name__}"}
        elif old_val != new_val:
            diffs[key] = {"old": old_val, "new": new_val}
    return diffs


# ── CLI flags ──

def pytest_addoption(parser):
    parser.addoption("--save-snapshots", action="store_true", default=False,
                     help="Save LLM outputs as snapshot files")
    parser.addoption("--update-snapshots", action="store_true", default=False,
                     help="Force update all snapshot files")


@pytest.fixture
def save_snapshots(request):
    return request.config.getoption("--save-snapshots")


@pytest.fixture
def update_snapshots(request):
    return request.config.getoption("--update-snapshots")
