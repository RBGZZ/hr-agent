"""Parse official-format SKILL.md files and select them deterministically by stage.

A skill = a directory with SKILL.md (YAML frontmatter: name/description/allowed-tools
+ Markdown body). Selection is by stage via STAGE_SKILL_MAP — NOT by LLM description
discovery — so the recruitment pipeline stays deterministic.
"""
from dataclasses import dataclass, field
from pathlib import Path
import yaml

SKILLS_ROOT = Path(__file__).parent
# Deterministic stage → skill mapping (skill dirs are named by stage).
STAGE_SKILL_MAP = {
    "screen": "screen",
    "pre_interview": "pre_interview",
    "interview": "interview",
    "decide": "decide",
}


@dataclass
class Skill:
    name: str
    description: str
    allowed_tools: list[str] = field(default_factory=list)
    required_tools: dict = field(default_factory=dict)
    body: str = ""
    dir: Path = None


def parse_skill(d: Path) -> Skill:
    d = Path(d)
    text = (d / "SKILL.md").read_text(encoding="utf-8")
    if not text.lstrip().startswith("---"):
        raise ValueError(f"{d}/SKILL.md missing YAML frontmatter")
    parts = text.split("---", 2)            # ['', frontmatter, body]
    if len(parts) < 3:
        raise ValueError(f"{d}/SKILL.md malformed frontmatter")
    meta = yaml.safe_load(parts[1]) or {}
    name = meta.get("name")
    if name != d.name:
        raise ValueError(f"skill name {name!r} must match dir name {d.name!r}")
    raw_required = meta.get("required-tools") or []
    required_tools = {}
    for item in raw_required:
        if ":" in item:
            tool_name, count = item.split(":", 1)
            required_tools[tool_name.strip()] = int(count)
        else:
            required_tools[item.strip()] = 1
    return Skill(
        name=name,
        description=meta.get("description", ""),
        allowed_tools=meta.get("allowed-tools") or [],
        required_tools=required_tools,
        body=parts[2].strip(),
        dir=d,
    )


class SkillRegistry:
    def __init__(self, root: Path, stage_skill_map: dict[str, str]):
        self.root = Path(root)
        self.map = stage_skill_map
        self._skills: dict[str, Skill] = {}
        for d in sorted(self.root.iterdir()):
            if d.is_dir() and (d / "SKILL.md").exists():
                sk = parse_skill(d)
                self._skills[sk.name] = sk

    def get(self, name: str) -> Skill:
        return self._skills[name]

    def for_stage(self, stage: str) -> Skill:
        return self._skills[self.map[stage]]

    def shared_references(self) -> str:
        """Concatenate `_shared/references/*.md` — injected into each skill's context."""
        refs_dir = self.root / "_shared" / "references"
        if not refs_dir.exists():
            return ""
        return "\n\n".join(p.read_text(encoding="utf-8") for p in sorted(refs_dir.glob("*.md")))


def default_registry() -> "SkillRegistry":
    return SkillRegistry(root=SKILLS_ROOT, stage_skill_map=STAGE_SKILL_MAP)
