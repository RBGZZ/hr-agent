import pytest
from pipeline.stage_machine import advance_stage, STAGES


def test_stages():
    assert STAGES == ["screen", "pre_interview", "interview", "decide"]


@pytest.mark.parametrize("stage,outcome,expected", [
    ("screen", "pass", "pre_interview"),
    ("screen", "advance", "pre_interview"),
    ("pre_interview", "advance", "interview"),
    ("interview", "pass", "decide"),
    ("screen", "fail", "decide"),
    ("pre_interview", "fail", "decide"),
    ("interview", "fail", "decide"),
    ("screen", "stay", "screen"),
])
def test_advance_stage(stage, outcome, expected):
    assert advance_stage(stage, outcome) == expected
