from skills.loader import parse_skill, SkillRegistry


def test_parse_skill(tmp_path):
    d = tmp_path / "screen"; d.mkdir()
    (d / "SKILL.md").write_text(
        "---\nname: screen\ndescription: Screen a candidate.\n"
        "allowed-tools: [get_candidate_resume, match_jd]\n---\n# Screen\nbody\n",
        encoding="utf-8")
    sk = parse_skill(d)
    assert sk.name == "screen"
    assert sk.allowed_tools == ["get_candidate_resume", "match_jd"]
    assert "body" in sk.body


def test_name_must_match_dir(tmp_path):
    import pytest
    d = tmp_path / "screen"; d.mkdir()
    (d / "SKILL.md").write_text("---\nname: wrong\ndescription: x\n---\nb\n", encoding="utf-8")
    with pytest.raises(ValueError):
        parse_skill(d)


def test_registry_loads_by_stage(tmp_path):
    for n in ("screen", "pre_interview"):
        d = tmp_path / n; d.mkdir()
        (d / "SKILL.md").write_text(f"---\nname: {n}\ndescription: x\n---\nb\n", encoding="utf-8")
    reg = SkillRegistry(root=tmp_path,
                        stage_skill_map={"screen": "screen", "pre_interview": "pre_interview"})
    assert reg.for_stage("screen").name == "screen"


def test_shared_references_loaded():
    from skills.loader import default_registry
    refs = default_registry().shared_references()
    assert "薪资" in refs            # FAQ content injected


def test_real_skills_parse_by_stage():
    from skills.loader import default_registry
    reg = default_registry()
    for stage in ("screen", "pre_interview", "interview", "decide"):
        assert reg.for_stage(stage).name == stage
    assert reg.for_stage("screen").allowed_tools == ["send_message", "get_candidate_resume", "match_jd"]
    assert reg.for_stage("pre_interview").allowed_tools == ["send_message", "schedule_interview", "get_conversation_history"]
    assert reg.for_stage("interview").allowed_tools == ["send_message", "get_candidate_resume", "save_score"]
    assert reg.for_stage("decide").allowed_tools == []   # human gate: no send tools by default

