"""Pipeline stage-transition rules."""
import pytest
from pipeline.rules import next_stage


@pytest.mark.parametrize("stage,verdict,expected", [
    ("tech_interview", "pass", "hr_interview"),
    ("hr_interview", "pass", "offer_pending"),
    ("tech_interview", "fail", "eliminated"),
    ("hr_interview", "fail", "eliminated"),
])
def test_next_stage(stage, verdict, expected):
    assert next_stage(stage, verdict) == expected


def test_unknown_stage_unchanged_on_pass():
    assert next_stage("communicating", "pass") == "communicating"
