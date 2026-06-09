import pytest
from pipeline.stage_machine import advance_stage, guard, STAGES


def test_stages():
    assert STAGES == ["communicate", "screen", "interview", "decide"]


@pytest.mark.parametrize("stage,outcome,expected", [
    ("communicate", "advance", "screen"),
    ("screen", "pass", "interview"),
    ("interview", "pass", "decide"),
    ("screen", "fail", "decide"),
    ("interview", "fail", "decide"),
    ("communicate", "stay", "communicate"),
])
def test_advance_stage(stage, outcome, expected):
    assert advance_stage(stage, outcome) == expected


def test_guard_blocks_screen_without_resume():
    # proposed communicate->screen but no resume → stays communicate
    assert guard("communicate", "screen", has_resume=False) == "communicate"
    assert guard("communicate", "screen", has_resume=True) == "screen"
