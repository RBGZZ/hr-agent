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
    for n in ("communicate", "screen"):
        d = tmp_path / n; d.mkdir()
        (d / "SKILL.md").write_text(f"---\nname: {n}\ndescription: x\n---\nb\n", encoding="utf-8")
    reg = SkillRegistry(root=tmp_path,
                        stage_skill_map={"communicate": "communicate", "screen": "screen"})
    assert reg.for_stage("screen").name == "screen"
