"""Snapshot system unit tests."""
import json
import tempfile
from pathlib import Path


def test_save_and_load_snapshot(tmp_path):
    from conftest import save_snapshot, load_snapshot, SNAPSHOTS_DIR
    import conftest
    # Override SNAPSHOTS_DIR to use tmp_path
    original = conftest.SNAPSHOTS_DIR
    conftest.SNAPSHOTS_DIR = tmp_path
    try:
        output = {"scene_type": "greeting", "confidence": 0.95}
        save_snapshot("route_scene", "test_001", output, model="deepseek-chat")

        snap = load_snapshot("route_scene", "test_001")
        assert snap is not None
        assert snap["test_id"] == "test_001"
        assert snap["output"] == output
        assert snap["model"] == "deepseek-chat"
        assert "timestamp" in snap
    finally:
        conftest.SNAPSHOTS_DIR = original


def test_load_snapshot_not_exists(tmp_path):
    from conftest import load_snapshot
    import conftest
    original = conftest.SNAPSHOTS_DIR
    conftest.SNAPSHOTS_DIR = tmp_path
    try:
        snap = load_snapshot("route_scene", "nonexistent")
        assert snap is None
    finally:
        conftest.SNAPSHOTS_DIR = original


def test_compare_snapshots_identical():
    from conftest import compare_snapshots
    old = {"scene_type": "greeting", "confidence": 0.95}
    new = {"scene_type": "greeting", "confidence": 0.95}
    diffs = compare_snapshots(old, new)
    assert diffs == {}


def test_compare_snapshots_value_changed():
    from conftest import compare_snapshots
    old = {"scene_type": "greeting", "confidence": 0.95}
    new = {"scene_type": "greeting", "confidence": 0.80}
    diffs = compare_snapshots(old, new)
    assert "confidence" in diffs


def test_compare_snapshots_field_added():
    from conftest import compare_snapshots
    old = {"scene_type": "greeting"}
    new = {"scene_type": "greeting", "confidence": 0.95}
    diffs = compare_snapshots(old, new)
    assert "confidence" in diffs


def test_compare_snapshots_field_removed():
    from conftest import compare_snapshots
    old = {"scene_type": "greeting", "confidence": 0.95}
    new = {"scene_type": "greeting"}
    diffs = compare_snapshots(old, new)
    assert "confidence" in diffs
