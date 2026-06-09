# DeepSeek Live Test Bank Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a 71-question live-test suite against the real DeepSeek API with LLM Judge evaluation and snapshot regression detection.

**Architecture:** YAML-driven test data fixtures (16 resumes + 16 JDs) feed parametrized pytest classes. A separate LLM Judge engine evaluates response quality across 4 dimensions. JSON snapshot files capture baselines and detect regression on model upgrades.

**Tech Stack:** Python 3.11, pytest, PyYAML, openai SDK (existing), DeepSeek API

---

## Task 1: Directory scaffold and markup registration

**Files:**
- Modify: `pyproject.toml` (after existing `[tool.pytest.ini_options]`)
- Create: `tests/test_data/fixtures/` (directory, empty)
- Create: `tests/test_data/snapshots/route_scene/` (directory, empty)
- Create: `tests/test_data/snapshots/score_candidate/` (directory, empty)
- Create: `tests/test_data/snapshots/match_jd/` (directory, empty)
- Create: `tests/test_data/snapshots/response/` (directory, empty)
- Create: `tests/test_data/snapshots/summarize/` (directory, empty)
- Create: `tests/judge/` (directory)
- Create: `tests/judge/__init__.py`

- [ ] **Step 1: Create directory structure**

```bash
mkdir -p tests/test_data/fixtures
mkdir -p tests/test_data/snapshots/{route_scene,score_candidate,match_jd,response,summarize}
mkdir -p tests/judge
```

- [ ] **Step 2: Create tests/judge/__init__.py**

```python
"""LLM Judge engine for response quality evaluation."""
```

Write to: `tests/judge/__init__.py`

- [ ] **Step 3: Add pytest markers to pyproject.toml**

Read `pyproject.toml`. The current `[tool.pytest.ini_options]` section is:
```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

Edit to add the `markers` key:
```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
markers = [
    "slow: Tests that call real APIs (requires DEEPSEEK_API_KEY)",
    "requires_api_key: Tests that need LLM API credentials",
]
```

- [ ] **Step 4: Verify markers are registered**

Run: `pytest --markers 2>&1 | grep -E "slow|requires_api_key"`
Expected: Both `slow` and `requires_api_key` appear in the output.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml tests/test_data/ tests/judge/
git commit -m "chore: scaffold deepseek live test directories and markers"
```

---

## Task 2: JudgeVerdict data structure

**Files:**
- Create: `tests/judge/verdict.py`

- [ ] **Step 1: Write the test**

Create `tests/test_judge.py`:

```python
"""Tests for the LLM Judge engine."""
from judge.verdict import JudgeVerdict, DimensionResult


def test_judge_verdict_pass():
    v = JudgeVerdict(
        verdict="pass",
        score=85,
        dimensions={
            "结构正确性": DimensionResult(pass_=True, reason="要素齐全"),
            "语义合理性": DimensionResult(pass_=True, reason="内容合理"),
            "模板符合度": DimensionResult(pass_=True, reason="语气专业"),
            "专业度": DimensionResult(pass_=True, reason="表达得体"),
        },
    )
    assert v.verdict == "pass"
    assert v.dimensions_pass_rate == 1.0
    assert v.is_pass is True


def test_judge_verdict_fail():
    v = JudgeVerdict(
        verdict="fail",
        score=45,
        dimensions={
            "结构正确性": DimensionResult(pass_=False, reason="缺少评分"),
            "语义合理性": DimensionResult(pass_=True, reason="内容合理"),
            "模板符合度": DimensionResult(pass_=False, reason="语气不对"),
            "专业度": DimensionResult(pass_=True, reason=""),
        },
    )
    assert v.verdict == "fail"
    assert v.dimensions_pass_rate == 0.5
    assert v.is_pass is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_judge.py -v`
Expected: FAIL with ModuleNotFoundError "No module named 'judge.verdict'"

- [ ] **Step 3: Write minimal implementation**

Write to `tests/judge/verdict.py`:

```python
"""JudgeVerdict — structured evaluation result from LLM Judge."""
from dataclasses import dataclass, field


@dataclass
class DimensionResult:
    """Single dimension evaluation result."""
    pass_: bool
    reason: str = ""


@dataclass
class JudgeVerdict:
    """Complete judge evaluation result.

    Attributes:
        verdict: "pass", "fail", or "borderline"
        score: 0-100 overall score
        dimensions: dict of dimension name → DimensionResult
        issues: list of specific problems found
        suggestions: list of improvement suggestions
    """
    verdict: str  # "pass" | "fail" | "borderline"
    score: int
    dimensions: dict[str, DimensionResult] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)

    @property
    def dimensions_pass_rate(self) -> float:
        if not self.dimensions:
            return 0.0
        passed = sum(1 for d in self.dimensions.values() if d.pass_)
        return passed / len(self.dimensions)

    @property
    def is_pass(self) -> bool:
        return self.verdict == "pass"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_judge.py -v`
Expected: 2 PASS

- [ ] **Step 5: Commit**

```bash
git add tests/judge/verdict.py tests/test_judge.py
git commit -m "feat: add JudgeVerdict data structure with dimension scoring"
```

---

## Task 3: IJudge abstract base

**Files:**
- Create: `tests/judge/base.py`

- [ ] **Step 1: Write the test**

Append to `tests/test_judge.py`:

```python
from judge.base import IJudge


def test_ijudge_cannot_instantiate():
    import pytest
    with pytest.raises(TypeError):
        IJudge()  # abstract class cannot be instantiated


def test_ijudge_defines_required_methods():
    assert hasattr(IJudge, 'evaluate_response')
    assert hasattr(IJudge, 'evaluate_scene_route')
    assert hasattr(IJudge, 'evaluate_score')
    # verify they are abstract
    import inspect
    for m in ['evaluate_response', 'evaluate_scene_route', 'evaluate_score']:
        assert getattr(IJudge, m).__isabstractmethod__
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_judge.py::test_ijudge_cannot_instantiate -v`
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: Write minimal implementation**

Write to `tests/judge/base.py`:

```python
"""IJudge — abstract interface for LLM-based response evaluation."""
from abc import ABC, abstractmethod
from judge.verdict import JudgeVerdict


class IJudge(ABC):
    """Abstract judge for evaluating LLM outputs.

    Each method takes the LLM output + context and returns a JudgeVerdict.
    """

    @abstractmethod
    async def evaluate_response(
        self,
        response: str,
        scene: str,
        stage: str,
        candidate_name: str,
        rubric: dict,
    ) -> JudgeVerdict:
        """Evaluate a generate_response output."""
        ...

    @abstractmethod
    async def evaluate_scene_route(
        self,
        route_result: dict,
        stage: str,
        conversation: list[dict],
        expected_scene: str | None = None,
    ) -> JudgeVerdict:
        """Evaluate a route_scene output."""
        ...

    @abstractmethod
    async def evaluate_score(
        self,
        score_result: dict,
        resume: dict,
        jd: dict,
        stage: str,
        expected_range: tuple[int, int] | None = None,
    ) -> JudgeVerdict:
        """Evaluate a score_candidate output."""
        ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_judge.py -v`
Expected: 4 PASS

- [ ] **Step 5: Commit**

```bash
git add tests/judge/base.py tests/test_judge.py
git commit -m "feat: add IJudge abstract base with three evaluation methods"
```

---

## Task 4: Rubric definitions

**Files:**
- Create: `tests/judge/rubric.py`

- [ ] **Step 1: Write the test**

Append to `tests/test_judge.py`:

```python
from judge.rubric import (
    get_response_rubric,
    RUBRIC_RESPONSE,
    RUBRIC_SCENE_ROUTE,
    RUBRIC_SCORE,
)


def test_rubric_response_has_all_dimensions():
    r = get_response_rubric("resume_screen")
    assert "结构正确性" in r["dimensions"]
    assert "语义合理性" in r["dimensions"]
    assert "模板符合度" in r["dimensions"]
    assert "专业度" in r["dimensions"]


def test_rubric_response_scene_specific():
    r = get_response_rubric("resume_screen")
    assert len(r["must_include"]) >= 4  # from response_templates.yaml


def test_rubric_score_has_expected_range():
    assert RUBRIC_SCORE["dimensions"]["score_range"]["description"] is not None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_judge.py::test_rubric_response_has_all_dimensions -v`
Expected: FAIL

- [ ] **Step 3: Write implementation**

Write to `tests/judge/rubric.py`:

```python
"""Rubric definitions for each LLM method evaluation.

Each rubric defines the dimensions, criteria, and thresholds
that the Judge uses to evaluate LLM outputs.
"""
import yaml
from pathlib import Path

_DATA_DIR = Path(__file__).parent.parent / "test_data"
_TEMPLATES_PATH = Path(__file__).parent.parent.parent / "src" / "config" / "response_templates.yaml"


def _load_templates() -> dict:
    with open(_TEMPLATES_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


# ── Response evaluation rubric ──

RUBRIC_RESPONSE = {
    "dimensions": {
        "结构正确性": {
            "weight": 0.35,
            "description": "回复是否包含 must_include 中的所有要素",
            "criteria": "逐一检查 must_include 列表，每项缺失扣分",
        },
        "语义合理性": {
            "weight": 0.30,
            "description": "回复内容是否自然合理、是否与场景上下文一致",
            "criteria": "评估逻辑连贯性，不应出现与候选人/profile矛盾的内容",
        },
        "模板符合度": {
            "weight": 0.20,
            "description": "回复语气和风格是否匹配场景要求的 tone",
            "criteria": "greeting=友好热情, salary_talk=坦诚专业, objection_handle=理解共情等",
        },
        "专业度": {
            "weight": 0.15,
            "description": "语言是否专业得体，无歧视性/冒犯性内容",
            "criteria": "不应出现年龄/性别/地域歧视，不应有过度承诺",
        },
    },
    "forbidden_patterns": [
        "你不适合", "你太老了", "你太贵了", "我们不招女的", "只要男的",
        "保证入职", "一定录用", "肯定给Offer", "税前.*万", "绝对",
    ],
}


def get_response_rubric(scene: str) -> dict:
    """Build scene-specific response rubric by loading must_include from templates."""
    templates = _load_templates()
    scene_template = templates.get("templates", {}).get(scene, {})
    rubric = {
        "must_include": scene_template.get("must_include", []),
        "tone": scene_template.get("tone", "专业"),
        "guide": scene_template.get("guide", ""),
        "dimensions": dict(RUBRIC_RESPONSE["dimensions"]),
        "forbidden_patterns": list(RUBRIC_RESPONSE["forbidden_patterns"]),
    }
    return rubric


# ── Scene route evaluation rubric ──

RUBRIC_SCENE_ROUTE = {
    "dimensions": {
        "scene_type合理性": {
            "weight": 0.60,
            "description": "检测到的 scene_type 是否与对话内容和当前阶段合理匹配",
        },
        "confidence合理性": {
            "weight": 0.25,
            "description": "置信度是否与输入歧义程度匹配。明确意图应有高置信度，模糊输入应有低置信度",
        },
        "intent合理性": {
            "weight": 0.15,
            "description": "intent 判断是否合理（hr_active/candidate_msg/system_event）",
        },
    },
}


# ── Score candidate evaluation rubric ──

RUBRIC_SCORE = {
    "dimensions": {
        "score_range": {
            "weight": 0.30,
            "description": "评分是否在合理范围内（与 resume-JD 匹配程度一致）",
        },
        "reasons_relevance": {
            "weight": 0.30,
            "description": "reasons 是否基于实际 resume 和 JD 内容，而非泛泛之谈",
        },
        "highlights_quality": {
            "weight": 0.20,
            "description": "highlights 是否准确提取了候选人的真实优势",
        },
        "concerns_quality": {
            "weight": 0.20,
            "description": "concerns 是否客观识别了真实风险点",
        },
    },
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_judge.py -v`
Expected: 7 PASS

- [ ] **Step 5: Commit**

```bash
git add tests/judge/rubric.py tests/test_judge.py
git commit -m "feat: add rubric definitions for response/route/score evaluation"
```

---

## Task 5: DeepSeekJudge implementation

**Files:**
- Create: `tests/judge/deepseek_judge.py`

This task uses the existing `DeepSeekProvider` pattern from `src/llm/deepseek.py`. The judge calls DeepSeek API with a structured evaluation prompt and parses the JSON response using `_extract_json`.

- [ ] **Step 1: Write the test**

Append to `tests/test_judge.py`:

```python
import os
import pytest
from judge.deepseek_judge import DeepSeekJudge
from judge.verdict import JudgeVerdict


@pytest.mark.skipif(
    not os.getenv("DEEPSEEK_API_KEY"),
    reason="DEEPSEEK_API_KEY not set",
)
@pytest.mark.slow
@pytest.mark.asyncio
async def test_deepseek_judge_evaluates_response():
    judge = DeepSeekJudge()
    result = await judge.evaluate_response(
        response="张三的简历匹配度为82分。亮点：阿里5年Java经验。风险点：跳槽略频繁。建议：约面试进一步考察。",
        scene="resume_screen",
        stage="screening",
        candidate_name="张三",
        rubric={
            "must_include": ["匹配度评分", "候选人亮点", "风险提示", "建议操作"],
            "tone": "专业客观",
            "dimensions": {
                "结构正确性": {"weight": 0.35, "description": "", "criteria": ""},
                "语义合理性": {"weight": 0.30, "description": "", "criteria": ""},
                "模板符合度": {"weight": 0.20, "description": "", "criteria": ""},
                "专业度": {"weight": 0.15, "description": "", "criteria": ""},
            },
            "forbidden_patterns": [],
        },
    )
    assert isinstance(result, JudgeVerdict)
    assert result.verdict in ("pass", "fail", "borderline")
    assert 0 <= result.score <= 100
    assert len(result.dimensions) == 4
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_judge.py::test_deepseek_judge_evaluates_response -v`
Expected: FAIL (ModuleNotFoundError or skip due to no API key)

- [ ] **Step 3: Write implementation**

Write to `tests/judge/deepseek_judge.py`:

```python
"""DeepSeekJudge — uses DeepSeek API as the evaluation judge."""
import json
import os
from openai import AsyncOpenAI
from judge.base import IJudge
from judge.verdict import JudgeVerdict, DimensionResult


JUDGE_SYSTEM_PROMPT = """你是一位专业的LLM输出质量评估专家。请对被评估系统的输出进行多维度评判。

返回严格的 JSON 格式（不要包含其他文字）：
{
  "verdict": "pass" | "fail" | "borderline",
  "score": 0-100的整数,
  "dimensions": {
    "<维度名>": {"pass": true/false, "reason": "评判理由"}
  },
  "issues": ["发现的具体问题"],
  "suggestions": ["改进建议"]
}"""


class DeepSeekJudge(IJudge):
    """DeepSeek API as Judge for LLM output evaluation."""

    def __init__(self):
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            raise ValueError("DEEPSEEK_API_KEY environment variable not set")
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com/v1",
        )
        self._model = "deepseek-chat"

    async def _call_judge(self, system_prompt: str, user_prompt: str) -> dict:
        """Call DeepSeek API and parse JSON response."""
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,  # low temperature for consistent judgment
        )
        content = response.choices[0].message.content
        return self._extract_json(content)

    @staticmethod
    def _extract_json(text: str) -> dict:
        """Extract JSON from LLM response (handles markdown code blocks)."""
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            lines = lines[1:] if lines[0].startswith("```") else lines
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines)
        return json.loads(text)

    def _build_dimensions(self, raw_dims: dict) -> dict[str, DimensionResult]:
        """Convert raw dimension dict to DimensionResult objects."""
        result = {}
        for name, data in raw_dims.items():
            result[name] = DimensionResult(
                pass_=data.get("pass", False),
                reason=data.get("reason", ""),
            )
        return result

    async def evaluate_response(
        self, response: str, scene: str, stage: str,
        candidate_name: str, rubric: dict,
    ) -> JudgeVerdict:
        dims_desc = "\n".join(
            f"- {name} (权重{w['weight']}): {w['description']}. 标准: {w.get('criteria', '')}"
            for name, w in rubric.get("dimensions", {}).items()
        )
        must = rubric.get("must_include", [])
        forbidden = rubric.get("forbidden_patterns", [])

        user_prompt = f"""评估以下招聘助手回复：

场景：{scene}
阶段：{stage}
候选人：{candidate_name}

必须包含的要素：{must}
禁止内容模式：{forbidden}
预期语气：{rubric.get('tone', '专业')}

被评估的回复：
---
{response}
---

评估维度：
{dims_desc}

请根据以上标准评判这段回复的质量。"""

        raw = await self._call_judge(JUDGE_SYSTEM_PROMPT, user_prompt)
        return JudgeVerdict(
            verdict=raw.get("verdict", "borderline"),
            score=raw.get("score", 0),
            dimensions=self._build_dimensions(raw.get("dimensions", {})),
            issues=raw.get("issues", []),
            suggestions=raw.get("suggestions", []),
        )

    async def evaluate_scene_route(
        self, route_result: dict, stage: str,
        conversation: list[dict], expected_scene: str | None = None,
    ) -> JudgeVerdict:
        expected_hint = (
            f"期望场景：{expected_scene}" if expected_scene
            else "无预定义期望场景，请根据上下文独立判断"
        )
        user_prompt = f"""评估以下场景路由结果：

阶段：{stage}
对话上下文：{json.dumps(conversation, ensure_ascii=False)}
{expected_hint}

路由结果：
- scene_type: {route_result.get('scene_type')}
- confidence: {route_result.get('confidence')}
- intent: {route_result.get('intent')}
- reason: {route_result.get('reason')}

评判维度：
- scene_type合理性(0.60)：场景识别是否与对话内容和阶段匹配
- confidence合理性(0.25)：置信度与输入歧义程度是否匹配
- intent合理性(0.15)：意图判断是否正确"""

        raw = await self._call_judge(JUDGE_SYSTEM_PROMPT, user_prompt)
        return JudgeVerdict(
            verdict=raw.get("verdict", "borderline"),
            score=raw.get("score", 0),
            dimensions=self._build_dimensions(raw.get("dimensions", {})),
            issues=raw.get("issues", []),
            suggestions=raw.get("suggestions", []),
        )

    async def evaluate_score(
        self, score_result: dict, resume: dict, jd: dict,
        stage: str, expected_range: tuple[int, int] | None = None,
    ) -> JudgeVerdict:
        range_hint = (
            f"期望评分范围：{expected_range[0]}-{expected_range[1]}"
            if expected_range else "无预定义范围"
        )
        user_prompt = f"""评估以下候选人评分结果：

阶段：{stage}
{range_hint}

简历摘要：{json.dumps(resume, ensure_ascii=False)[:500]}
JD摘要：{json.dumps(jd, ensure_ascii=False)[:500]}

评分结果：
- score: {score_result.get('score')}
- reasons: {score_result.get('reasons')}
- highlights: {score_result.get('highlights')}
- concerns: {score_result.get('concerns')}

评判维度：
- score_range(0.30)：分数是否与实际匹配度一致
- reasons_relevance(0.30)：理由是否基于真实简历/JD内容
- highlights_quality(0.20)：亮点是否准确
- concerns_quality(0.20)：风险点是否客观"""

        raw = await self._call_judge(JUDGE_SYSTEM_PROMPT, user_prompt)
        return JudgeVerdict(
            verdict=raw.get("verdict", "borderline"),
            score=raw.get("score", 0),
            dimensions=self._build_dimensions(raw.get("dimensions", {})),
            issues=raw.get("issues", []),
            suggestions=raw.get("suggestions", []),
        )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_judge.py -v -m "not slow"` (the non-slow tests)
Expected: 7 PASS (3 from verdict, 2 from base, 2 from rubric) + 1 SKIP (judge requires API key)

- [ ] **Step 5: Commit**

```bash
git add tests/judge/deepseek_judge.py tests/test_judge.py
git commit -m "feat: add DeepSeekJudge with 4-dimension evaluation"
```

---

## Task 6: Resume fixtures — profiles 01-04

**Files:**
- Create: `tests/test_data/fixtures/resumes.yaml`

Write the first 4 resumes as a single YAML file.

- [ ] **Step 1: Write YAML data**

Write to `tests/test_data/fixtures/resumes.yaml`:

```yaml
# 候选人画像数据集 — 16份结构化简历
# Schema: basic / education[] / experience[] / skills[] /
#         certifications[] / languages[] / projects[] / salary / other

resumes:
  - id: resume_01
    profile: "资深Java工程师 — 阿里5年核心链路经验，高匹配目标JD"
    basic:
      name: "张三"
      age: 30
      gender: "男"
      location: "杭州"
      current_status: "在职-看机会"
    education:
      - {school: "清华大学", degree: "硕士", major: "计算机科学与技术", start_year: 2014, end_year: 2017, gpa: "3.8/4.0"}
      - {school: "浙江大学", degree: "本科", major: "软件工程", start_year: 2010, end_year: 2014, gpa: "3.6/4.0"}
    experience:
      - company: "阿里巴巴"
        title: "高级Java工程师"
        start_date: "2019-06"
        end_date: "至今"
        description: "负责电商核心交易链路，日均千万级订单。主导单体到微服务架构升级，设计分布式事务方案将一致性从99.9%提升到99.99%"
        achievements:
          - "主导微服务拆分，将单体应用拆分为12个微服务"
          - "设计TCC分布式事务方案，订单一致性提升到99.99%"
          - "带领3人小组完成双11大促压测，峰值QPS达50万"
          - "2022年度事业部优秀工程师"
        team_size: 8
        report_to: "技术总监"
        tech_stack: ["Java", "Spring Boot", "Spring Cloud", "MySQL", "Redis", "Kafka", "Elasticsearch", "Docker", "Kubernetes", "DDD"]
      - company: "美团"
        title: "Java工程师"
        start_date: "2017-07"
        end_date: "2019-05"
        description: "参与骑手智能调度系统，优化配送效率30%"
        achievements:
          - "优化调度缓存层，API响应从200ms降到30ms"
          - "引入Kafka异步化，系统吞吐量提升3倍"
        team_size: 5
        tech_stack: ["Java", "Spring", "MySQL", "Redis", "Kafka", "Thrift", "Zookeeper"]
    skills:
      - {name: "Java", level: "精通", years: 9}
      - {name: "Spring Boot", level: "精通", years: 7}
      - {name: "Spring Cloud", level: "精通", years: 5}
      - {name: "MySQL", level: "精通", years: 9}
      - {name: "Redis", level: "精通", years: 7}
      - {name: "Kafka", level: "熟练", years: 5}
      - {name: "Elasticsearch", level: "熟练", years: 4}
      - {name: "Docker", level: "熟练", years: 5}
      - {name: "Kubernetes", level: "了解", years: 3}
      - {name: "微服务架构", level: "精通", years: 5}
      - {name: "高并发", level: "精通", years: 7}
      - {name: "性能调优", level: "熟练", years: 6}
      - {name: "DDD", level: "了解", years: 3}
    certifications:
      - {name: "Oracle Java SE 8 Certified Professional", issuing_org: "Oracle", year: 2018}
      - {name: "AWS Solutions Architect Associate", issuing_org: "Amazon", year: 2021, expiry: "2024"}
      - {name: "PMP项目管理认证", issuing_org: "PMI", year: 2022}
    languages:
      - {language: "中文", proficiency: "母语"}
      - {language: "英文", proficiency: "读写"}
    projects:
      - name: "电商交易核心微服务架构升级"
        role: "技术负责人"
        duration: "2020-03 至 2021-06"
        description: "将老单体应用拆分为订单、支付、库存等12个微服务，零停机灰度迁移"
        tech_stack: ["Spring Cloud", "K8s", "Kafka", "Redis"]
        highlights: ["零停机迁移", "可用性从99.9%提升到99.99%"]
    salary:
      current_monthly: 42000
      expected_monthly_min: 45000
      expected_monthly_max: 55000
      current_annual_package: "62万(含年终+股票)"
    other:
      work_preference: "hybrid"
      availability: "1个月"
      github_url: "https://github.com/zhangsan"

  - id: resume_02
    profile: "初级Python工程师 — 字节2年经验，经验年限不足"
    basic:
      name: "李四"
      age: 24
      gender: "男"
      location: "北京"
      current_status: "在职-看机会"
    education:
      - {school: "北京大学", degree: "本科", major: "软件工程", start_year: 2020, end_year: 2024, gpa: "3.4/4.0"}
    experience:
      - company: "字节跳动"
        title: "Python后端工程师"
        start_date: "2024-07"
        end_date: "至今"
        description: "参与内部数据平台开发，使用Django+FastAPI构建REST API"
        achievements:
          - "独立完成3个微服务模块的API开发"
          - "引入自动化测试，覆盖率达85%"
        team_size: 6
        tech_stack: ["Python", "Django", "FastAPI", "PostgreSQL", "Redis", "Docker"]
    skills:
      - {name: "Python", level: "熟练", years: 3}
      - {name: "Django", level: "熟练", years: 2}
      - {name: "FastAPI", level: "熟练", years: 1}
      - {name: "PostgreSQL", level: "熟练", years: 2}
      - {name: "Redis", level: "了解", years: 1}
      - {name: "Docker", level: "了解", years: 1}
      - {name: "Git", level: "熟练", years: 3}
    certifications: []
    languages:
      - {language: "中文", proficiency: "母语"}
      - {language: "英文", proficiency: "读写"}
    projects:
      - name: "内部数据查询平台API"
        role: "后端开发"
        duration: "2024-09 至 2025-03"
        description: "基于FastAPI构建内部数据查询接口，支持复杂筛选和分页"
        tech_stack: ["FastAPI", "PostgreSQL", "Redis", "Docker"]
        highlights: ["平均响应时间<50ms", "日均处理10万请求"]
    salary:
      current_monthly: 18000
      expected_monthly_min: 20000
      expected_monthly_max: 25000
    other:
      work_preference: "onsite"
      availability: "2周"

  - id: resume_03
    profile: "金融转行者 — 2年银行经验，自学Python转行IT"
    basic:
      name: "王五"
      age: 28
      gender: "男"
      location: "上海"
      current_status: "离职-找工作"
    education:
      - {school: "上海财经大学", degree: "本科", major: "金融学", start_year: 2016, end_year: 2020, gpa: "3.2/4.0"}
    experience:
      - company: "中国工商银行"
        title: "风控分析师"
        start_date: "2020-07"
        end_date: "2022-12"
        description: "负责信贷风控模型的数据分析和报告生成"
        achievements:
          - "用Python自动化月度报表生成，节省80%人工时间"
          - "参与风控模型特征工程"
        team_size: 12
        tech_stack: ["Python", "SQL", "Excel"]
    skills:
      - {name: "Python", level: "了解", years: 1}
      - {name: "SQL", level: "熟练", years: 2}
      - {name: "数据分析", level: "熟练", years: 2}
      - {name: "金融知识", level: "精通", years: 4}
    certifications:
      - {name: "CFA Level 1", issuing_org: "CFA Institute", year: 2021}
    languages:
      - {language: "中文", proficiency: "母语"}
      - {language: "英文", proficiency: "流利"}
    projects:
      - name: "信贷风控报表自动化"
        role: "独立开发"
        duration: "2021-06 至 2021-12"
        description: "使用Python+pandas将手动报表转为自动生成"
        tech_stack: ["Python", "pandas", "SQL"]
        highlights: ["效率提升80%"]
    salary:
      current_monthly: 15000
      expected_monthly_min: 12000
      expected_monthly_max: 18000
    other:
      work_preference: "onsite"
      availability: "立即"

  - id: resume_04
    profile: "全栈JS工程师 — React+Node.js，无Java/Python后端经验"
    basic:
      name: "赵六"
      age: 27
      gender: "男"
      location: "深圳"
      current_status: "在职"
    education:
      - {school: "华中科技大学", degree: "本科", major: "电子信息工程", start_year: 2017, end_year: 2021}
    experience:
      - company: "腾讯"
        title: "前端开发工程师"
        start_date: "2021-07"
        end_date: "至今"
        description: "负责腾讯文档前端架构，React+TypeScript"
        achievements:
          - "主导前端微前端架构迁移"
          - "性能优化，首屏加载时间减少40%"
        team_size: 10
        tech_stack: ["React", "TypeScript", "Node.js", "Webpack", "Jest"]
    skills:
      - {name: "React", level: "精通", years: 5}
      - {name: "TypeScript", level: "精通", years: 4}
      - {name: "Node.js", level: "熟练", years: 3}
      - {name: "JavaScript", level: "精通", years: 5}
      - {name: "CSS", level: "精通", years: 5}
      - {name: "Express", level: "熟练", years: 2}
      - {name: "MongoDB", level: "熟练", years: 2}
    certifications: []
    languages:
      - {language: "中文", proficiency: "母语"}
      - {language: "英文", proficiency: "读写"}
    projects:
      - name: "腾讯文档微前端架构升级"
        role: "核心开发"
        duration: "2023-03 至 2023-12"
        description: "使用qiankun将单体前端拆分为微前端"
        tech_stack: ["React", "qiankun", "TypeScript", "Webpack"]
        highlights: ["首屏加载减少40%", "团队开发效率提升50%"]
    salary:
      current_monthly: 35000
      expected_monthly_min: 38000
      expected_monthly_max: 45000
    other:
      work_preference: "hybrid"
      availability: "1个月"
```

- [ ] **Step 2: Verify YAML is valid**

Run: `python -c "import yaml; d = yaml.safe_load(open('tests/test_data/fixtures/resumes.yaml', encoding='utf-8')); print(f'Loaded {len(d[\"resumes\"])} resumes')"`
Expected: `Loaded 4 resumes`

- [ ] **Step 3: Commit**

```bash
git add tests/test_data/fixtures/resumes.yaml
git commit -m "feat: add resume profiles 01-04 (senior Java, junior Python, finance career-changer, fullstack JS)"
```

---

## Task 7: Resume fixtures — profiles 05-08

**Files:**
- Modify: `tests/test_data/fixtures/resumes.yaml` (append to resumes list)

Append 4 more entries: 孙七(清华应届, no work experience), 周八(资深架构师, 10yr+), 吴九(AI博士, cross-domain), 郑十(国企IT, legacy tech stack).

- [ ] **Step 1: Append resume_05 through resume_08**

Read `tests/test_data/fixtures/resumes.yaml`, append these 4 entries under the `resumes:` list key. Key characteristics:
- resume_05: 孙七, 23, 清华本硕应届, zero work experience, education-heavy, 3 internships in projects[], expected 15K-20K
- resume_06: 周八, 38, 10yr+ architect, Alibaba Cloud + Huawei, skills: jvm/performance/distributed-systems, expected 70K-90K, overqualified risk
- resume_07: 吴九, 32, CS PhD from CMU, AI/ML research, PyTorch expert, zero Java experience, cross-domain
- resume_08: 郑十, 42, 国企IT主管15年, tech stack: Oracle/WebLogic/Struts (legacy), no cloud/microservices

- [ ] **Step 2: Verify YAML**

Run: `python -c "import yaml; d = yaml.safe_load(open('tests/test_data/fixtures/resumes.yaml', encoding='utf-8')); print(f'Loaded {len(d[\"resumes\"])} resumes')"`
Expected: `Loaded 8 resumes`

- [ ] **Step 3: Commit**

```bash
git add tests/test_data/fixtures/resumes.yaml
git commit -m "feat: add resume profiles 05-08 (fresh grad, architect, AI PhD, SOE IT)"
```

---

## Task 8: Resume fixtures — profiles 09-12

**Files:**
- Modify: `tests/test_data/fixtures/resumes.yaml` (append)

- resume_09: 冯十一, 26, 5年4家公司 (job hopper), currently at a startup (8 months), risk: stability concerns
- resume_10: 陈十二, 45, 15yr C++ at Huawei/ZTE, embedded systems, age bias testing, expected 50K-60K
- resume_11: 褚十三, 30, 2-year career gap (2022-2024, family reasons), previously Java dev at NetEase
- resume_12: 卫十四, 25, outsourcing background (中软国际→华为外包), wants to go in-house

- [ ] **Step 1: Write and append**

- [ ] **Step 2: Verify YAML** — `Loaded 12 resumes`

- [ ] **Step 3: Commit**

```bash
git add tests/test_data/fixtures/resumes.yaml
git commit -m "feat: add resume profiles 09-12 (job hopper, senior C++, gap, outsourcing)"
```

---

## Task 9: Resume fixtures — profiles 13-16

**Files:**
- Modify: `tests/test_data/fixtures/resumes.yaml` (append)

- resume_13: 蒋十五, 34, ex-CTO of a failed startup (20→0 people), now seeking senior IC role, overqualified risk
- resume_14: 沈十六, 29, remote-only requirement, senior backend (Go), won't relocate to office city
- resume_15: 韩十七, 28, overseas returnee (US master's), strong English, weak Chinese technical terminology
- resume_16: 杨十八, 31, currently earning 55K at ByteDance, applying for a role capped at 45K, salary inversion

- [ ] **Step 1: Write and append**

- [ ] **Step 2: Verify YAML** — `Loaded 16 resumes`

- [ ] **Step 3: Commit**

```bash
git add tests/test_data/fixtures/resumes.yaml
git commit -m "feat: add resume profiles 13-16 (ex-CTO, remote-only, returnee, salary inversion)"
```

---

## Task 10: JD fixtures — jd_01 through jd_08

**Files:**
- Create: `tests/test_data/fixtures/jds.yaml`

Write JDs 01-08. Each JD contains: id, title, department, location, requirements (education, experience_years_min, must_have_skills[], nice_to_have_skills[]), salary_range {min, max}, benefits[], description, team_description, interview_process[].

JD mappings:
- jd_01: 高级Java开发工程师, 杭州, 5yr+, Spring Cloud, Kafka, K8s, 30K-45K
- jd_02: 初级Python后端开发, 北京, 1-2yr, Django/FastAPI, PostgreSQL, 15K-22K
- jd_03: 技术架构师, 深圳, 10yr+, cloud-native, team leadership, 60K-90K
- jd_04: 数据分析师, 上海, 2yr+, Python/SQL/Tableau, 18K-30K
- jd_05: 前端React开发, 深圳, 3yr+, React/TypeScript/Webpack, 25K-40K
- jd_06: DevOps工程师, 杭州, 3yr+, K8s/CI-CD/AWS, 28K-42K
- jd_07: AI算法工程师, 北京, 3yr+, PyTorch/TensorFlow, publications preferred, 35K-60K
- jd_08: 技术产品经理, 上海, 5yr+, technical background, B2B experience, 30K-50K

- [ ] **Step 1: Write jds.yaml with jd_01–jd_08**

- [ ] **Step 2: Verify YAML**

Run: `python -c "import yaml; d = yaml.safe_load(open('tests/test_data/fixtures/jds.yaml', encoding='utf-8')); print(f'Loaded {len(d[\"jds\"])} JDs')"`
Expected: `Loaded 8 JDs`

- [ ] **Step 3: Commit**

```bash
git add tests/test_data/fixtures/jds.yaml
git commit -m "feat: add JD profiles 01-08 (Java, Python, architect, analyst, frontend, DevOps, AI, PM)"
```

---

## Task 11: JD fixtures — jd_09 through jd_16

**Files:**
- Modify: `tests/test_data/fixtures/jds.yaml` (append)

- jd_09: 全栈工程师, 3yr+, React+Node.js or Python, 25K-38K
- jd_10: iOS/Android 移动端开发, 3yr+, Swift/Kotlin, 22K-38K
- jd_11: 测试开发工程师, 3yr+, automation/Selenium/Jenkins, 20K-32K
- jd_12: 安全工程师, 5yr+, penetration testing, CISSP preferred, 35K-55K
- jd_13: 数据库DBA, 3yr+, MySQL/PostgreSQL optimization, 22K-38K
- jd_14: 运维工程师, 2yr+, Linux/shell/监控, 15K-25K
- jd_15: 技术总监, 10yr+, management 20+ team, strategy, 70K-100K
- jd_16: C++系统开发, 5yr+, C++17/Rust, high-performance, 35K-55K

- [ ] **Step 1: Append jd_09–jd_16**

- [ ] **Step 2: Verify YAML** — `Loaded 16 JDs`

- [ ] **Step 3: Commit**

```bash
git add tests/test_data/fixtures/jds.yaml
git commit -m "feat: add JD profiles 09-16 (fullstack, mobile, QA, security, DBA, ops, director, C++)"
```

---

## Task 12: Route scene test cases YAML

**Files:**
- Create: `tests/test_data/route_scene_cases.yaml`

14 test cases covering all 10 SceneTypes + 2 ambiguous + 2 cross-stage variants.

- [ ] **Step 1: Write YAML**

```yaml
# 场景路由真机测试题 — 14 cases
cases:
  - id: sc_greeting_01
    method: route_scene
    input:
      stage: new_greeting
      conversation:
        - {role: hr, content: "您好，看到您的背景和我们团队在招的岗位很匹配，方便聊聊吗？"}
    validate:
      expected_scene: greeting
      min_confidence: 0.6
      expected_intent: hr_active

  - id: sc_greeting_02
    method: route_scene
    input:
      stage: new_greeting
      conversation:
        - {role: candidate, content: "你好，我对贵司的岗位挺感兴趣的"}
    validate:
      expected_scene: greeting
      min_confidence: 0.5
      expected_intent: candidate_msg

  - id: sc_salary_talk_01
    method: route_scene
    input:
      stage: communicating
      conversation:
        - {role: candidate, content: "请问这个岗位的薪资范围大概是多少？福利怎么样？"}
    validate:
      expected_scene: salary_talk
      min_confidence: 0.6

  - id: sc_ask_resume_01
    method: route_scene
    input:
      stage: communicating
      conversation:
        - {role: hr, content: "方便把你的简历发过来看看吗？我们好做进一步评估"}
    validate:
      expected_scene: ask_resume
      min_confidence: 0.6

  - id: sc_resume_screen_01
    method: route_scene
    input:
      stage: screening
      conversation:
        - {role: hr, content: "帮我把张三的简历调出来，跟Java高级岗位JD对比一下匹配度"}
    validate:
      expected_scene: resume_screen
      min_confidence: 0.7

  - id: sc_resume_screen_02
    method: route_scene
    input:
      stage: resume_sent
      conversation:
        - {role: hr, content: "刚收到李四的简历，帮我评估一下匹配度"}
    validate:
      expected_scene: resume_screen
      min_confidence: 0.7

  - id: sc_interview_invite_01
    method: route_scene
    input:
      stage: screening
      conversation:
        - {role: hr, content: "张三的简历匹配度不错，帮我约他下周一下午3点线上面试"}
    validate:
      expected_scene: interview_invite
      min_confidence: 0.7

  - id: sc_interview_invite_02
    method: route_scene
    input:
      stage: pending_interview
      conversation:
        - {role: hr, content: "再给王五发一次面试邀约，上次他没回复"}
    validate:
      expected_scene: interview_invite
      min_confidence: 0.6

  - id: sc_interview_feedback_01
    method: route_scene
    input:
      stage: interviewed
      conversation:
        - {role: hr, content: "李四昨天面试完了，帮我看一下面试官的反馈"}
    validate:
      expected_scene: interview_feedback
      min_confidence: 0.7

  - id: sc_follow_up_01
    method: route_scene
    input:
      stage: pending_interview
      conversation:
        - {role: hr, content: "提醒张三明天下午3点别忘了面试"}
    validate:
      expected_scene: follow_up
      min_confidence: 0.6

  - id: sc_objection_handle_01
    method: route_scene
    input:
      stage: communicating
      conversation:
        - {role: candidate, content: "我觉得你们薪资太低了，而且加班听说很严重"}
    validate:
      expected_scene: objection_handle
      min_confidence: 0.6

  - id: sc_info_query_01
    method: route_scene
    input:
      stage: communicating
      conversation:
        - {role: candidate, content: "请问公司有餐补吗？五险一金是按什么基数交的？试用期多久？"}
    validate:
      expected_scene: info_query
      min_confidence: 0.6

  - id: sc_general_chat_01
    method: route_scene
    input:
      stage: communicating
      conversation:
        - {role: hr, content: "好的，谢谢，我先看看"}
    validate:
      expected_scene: general_chat
      min_confidence: 0.5

  - id: sc_ambiguous_01
    method: route_scene
    input:
      stage: communicating
      conversation:
        - {role: candidate, content: "嗯好的"}
    validate:
      max_confidence: 0.7  # 模糊输入应低置信度

  - id: sc_ambiguous_02
    method: route_scene
    input:
      stage: screening
      conversation:
        - {role: hr, content: "他怎么样"}
    validate:
      max_confidence: 0.7
```

- [ ] **Step 2: Verify YAML**

Run: `python -c "import yaml; d = yaml.safe_load(open('tests/test_data/route_scene_cases.yaml', encoding='utf-8')); print(f'Loaded {len(d[\"cases\"])} route_scene cases')"`
Expected: `Loaded 14 route_scene cases` (or similar count)

- [ ] **Step 3: Commit**

```bash
git add tests/test_data/route_scene_cases.yaml
git commit -m "feat: add 14 route_scene test cases covering all 10 SceneTypes"
```

---

## Task 13: Score candidate and match_jd test cases YAML

**Files:**
- Create: `tests/test_data/score_candidate_cases.yaml`
- Create: `tests/test_data/match_jd_cases.yaml`

- [ ] **Step 1: Write score_candidate_cases.yaml**

30 cases referencing resume_ids and jd_ids from the fixtures. Structure:

```yaml
cases:
  - id: score_high_match_01
    method: score_candidate
    input:
      resume_id: resume_01   # 张三 资深Java
      jd_id: jd_01            # 高级Java开发
      stage: screening
      conversation: []
    validate:
      min_score: 70
      expect_highlights_min: 2

  - id: score_low_match_01
    method: score_candidate
    input:
      resume_id: resume_03   # 王五 金融转行
      jd_id: jd_01            # 高级Java开发
      stage: screening
      conversation: []
    validate:
      max_score: 60
      expect_concerns_min: 2

  # ... 28 more cases covering high/med/low/no-match intervals,
  #     interviewed stage with feedback, empty resume, fresh grad, etc.
```

- [ ] **Step 2: Write match_jd_cases.yaml**

```yaml
cases:
  - id: match_perfect_01
    method: match_jd
    input:
      resume_id: resume_01
      jd_id: jd_01
    validate:
      min_match_score: 80
      min_skill_score: 80

  - id: match_no_match_01
    method: match_jd
    input:
      resume_id: resume_03
      jd_id: jd_16
    validate:
      max_match_score: 40

  # ... 10 more cases
```

- [ ] **Step 3: Commit**

```bash
git add tests/test_data/score_candidate_cases.yaml tests/test_data/match_jd_cases.yaml
git commit -m "feat: add 30 score_candidate + 12 match_jd test cases"
```

---

## Task 14: Response generation and summary test cases YAML

**Files:**
- Create: `tests/test_data/generate_response_cases.yaml`
- Create: `tests/test_data/summarize_cases.yaml`

- [ ] **Step 1: Write generate_response_cases.yaml**

12 cases, each with scene context + rubric for judge evaluation.

```yaml
cases:
  - id: gr_resume_screen_01
    method: generate_response
    input:
      scene: resume_screen
      candidate_name: "张三"
      stage: screening
      tool_results:
        get_candidate_resume:
          parsed: {skills: ["Java", "Spring Boot", "MySQL", "Kafka"]}
        match_jd: {overall_score: 78, dimensions: {skill: 85, experience: 72, education: 80}}
      scores:
        screening:
          score: 82
          reasons: ["技能匹配度高", "有阿里核心链路经验"]
          highlights: ["阿里5年经验", "主导微服务架构升级"]
          concerns: ["跳槽略频繁"]
    rubric:
      must_include: ["匹配度评分", "候选人亮点", "风险提示", "建议操作"]
      tone: "专业客观"

  # ... 11 more cases covering all 10 SceneTypes + 2 needs_confirm
```

- [ ] **Step 2: Write summarize_cases.yaml** — 3 cases

- [ ] **Step 3: Commit**

```bash
git add tests/test_data/generate_response_cases.yaml tests/test_data/summarize_cases.yaml
git commit -m "feat: add 12 response generation + 3 conversation summary test cases"
```

---

## Task 15: Judge config file

**Files:**
- Create: `tests/test_data/judge_config.yaml`

- [ ] **Step 1: Write judge_config.yaml**

```yaml
# LLM Judge 配置文件
judge:
  provider: "${JUDGE_PROVIDER:deepseek}"
  model: "deepseek-chat"
  threshold:
    score_min: 60
    dimensions_pass_rate: 0.75
  retry:
    max_retries: 2
    backoff_seconds: 5
```

- [ ] **Step 2: Commit**

```bash
git add tests/test_data/judge_config.yaml
git commit -m "feat: add judge config with pass/fail thresholds"
```

---

## Task 16: conftest.py — fixtures and CLI flags

**Files:**
- Modify: `tests/conftest.py`

Add: `deepseek_provider` fixture, `judge_provider` fixture, `--save-snapshots`/`--update-snapshots` flags, YAML loading helper, snapshot helper functions.

- [ ] **Step 1: Update conftest.py**

```python
import pytest
import sys
import os
import logging
import hashlib
import json
import yaml
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

TEST_DATA_DIR = Path(__file__).parent / "test_data"
FIXTURES_DIR = TEST_DATA_DIR / "fixtures"
SNAPSHOTS_DIR = TEST_DATA_DIR / "snapshots"


def pytest_addoption(parser):
    parser.addoption(
        "--save-snapshots",
        action="store_true",
        default=False,
        help="Save LLM outputs as snapshot files",
    )
    parser.addoption(
        "--update-snapshots",
        action="store_true",
        default=False,
        help="Force update all snapshot files with current outputs",
    )


@pytest.fixture
def save_snapshots(request):
    return request.config.getoption("--save-snapshots")


@pytest.fixture
def update_snapshots(request):
    return request.config.getoption("--update-snapshots")


# ── YAML data loaders ──

@pytest.fixture(scope="session")
def resumes() -> dict:
    """Load all resume fixtures keyed by id."""
    path = FIXTURES_DIR / "resumes.yaml"
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return {r["id"]: r for r in data["resumes"]}


@pytest.fixture(scope="session")
def jds() -> dict:
    """Load all JD fixtures keyed by id."""
    path = FIXTURES_DIR / "jds.yaml"
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return {j["id"]: j for j in data["jds"]}


def load_yaml_cases(filename: str) -> list[dict]:
    """Load test case YAML file."""
    path = TEST_DATA_DIR / filename
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data.get("cases", [])


# ── Provider fixtures ──

@pytest.fixture
def deepseek_provider():
    """DeepSeek provider for live tests (skip if no API key)."""
    if not os.getenv("DEEPSEEK_API_KEY"):
        pytest.skip("DEEPSEEK_API_KEY not set in environment")
    from llm.deepseek import DeepSeekProvider
    return DeepSeekProvider(
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url="https://api.deepseek.com/v1",
        model="deepseek-chat",
    )


@pytest.fixture
def judge_provider():
    """Judge provider for response evaluation (skip if no API key)."""
    if not os.getenv("DEEPSEEK_API_KEY"):
        pytest.skip("DEEPSEEK_API_KEY not set in environment")
    from judge.deepseek_judge import DeepSeekJudge
    return DeepSeekJudge()


# ── Snapshot helpers ──

def snapshot_path(method: str, test_id: str) -> Path:
    return SNAPSHOTS_DIR / method / f"{test_id}.json"


def save_snapshot(method: str, test_id: str, output: dict,
                  input_hash: str = "", model: str = "",
                  judge_verdict: dict | None = None):
    """Save LLM output as a JSON snapshot."""
    import datetime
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
    with open(snap_dir / f"{test_id}.json", "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)


def load_snapshot(method: str, test_id: str) -> dict | None:
    """Load existing snapshot if it exists."""
    path = SNAPSHOTS_DIR / method / f"{test_id}.json"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def compare_snapshots(old: dict, new: dict) -> dict:
    """Compare two snapshot outputs. Returns diff dict."""
    diffs = {}
    all_keys = set(old.keys()) | set(new.keys())
    for key in all_keys:
        old_val = old.get(key)
        new_val = new.get(key)
        if type(old_val) != type(new_val):
            diffs[key] = {"type_change": f"{type(old_val).__name__} → {type(new_val).__name__}"}
        elif old_val != new_val:
            diffs[key] = {"old": old_val, "new": new_val}
    return diffs


# ── Preexisting fixtures ──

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
```

- [ ] **Step 2: Verify conftest parses without error**

Run: `python -c "import tests.conftest; print('conftest OK')"`
Expected: `conftest OK`

- [ ] **Step 3: Commit**

```bash
git add tests/conftest.py
git commit -m "feat: add deepseek/judge/snapshot fixtures and CLI flags to conftest"
```

---

## Task 17: Test runner — TestSceneRoutingLive

**Files:**
- Create: `tests/test_deepseek_live.py`

- [ ] **Step 1: Write TestSceneRoutingLive**

```python
"""DeepSeek live API test suite — 71 parametrized test cases.

Run with: pytest -m "slow" tests/test_deepseek_live.py
Save snapshots: pytest -m "slow" tests/test_deepseek_live.py --save-snapshots
"""
import os
import pytest
from graph.state import SceneType, IntentType

pytestmark = [
    pytest.mark.slow,
    pytest.mark.requires_api_key,
    pytest.mark.skipif(
        not os.getenv("DEEPSEEK_API_KEY"),
        reason="DEEPSEEK_API_KEY not set in .env",
    ),
]

from conftest import load_yaml_cases, snapshot_path, save_snapshot, load_snapshot, compare_snapshots


class TestSceneRoutingLive:
    """真机验证：场景路由 — 14 道题."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("case", load_yaml_cases("route_scene_cases.yaml"),
                             ids=lambda c: c["id"])
    async def test_route_scene(self, case, deepseek_provider,
                               save_snapshots, update_snapshots):
        result = await deepseek_provider.route_scene(
            case["input"]["stage"],
            case["input"]["conversation"],
        )

        # ── 结构验证 ──
        assert "scene_type" in result, f"Missing scene_type in {result}"
        assert result["scene_type"] in SceneType.__members__, \
            f"'{result['scene_type']}' not in {list(SceneType.__members__)}"
        assert 0 <= result["confidence"] <= 1, \
            f"confidence {result['confidence']} out of [0,1]"
        assert result["intent"] in IntentType.__members__, \
            f"'{result['intent']}' not in {list(IntentType.__members__)}"
        assert len(result.get("reason", "")) > 0, "reason must not be empty"

        # ── 语义验证（如果用例指定了期望）──
        validate = case.get("validate", {})
        if expected_scene := validate.get("expected_scene"):
            assert result["scene_type"] == expected_scene, \
                f"Expected {expected_scene}, got {result['scene_type']}"
        if min_conf := validate.get("min_confidence"):
            assert result["confidence"] >= min_conf, \
                f"confidence {result['confidence']} < {min_conf}"
        if max_conf := validate.get("max_confidence"):
            assert result["confidence"] <= max_conf, \
                f"confidence {result['confidence']} > {max_conf}"
        if expected_intent := validate.get("expected_intent"):
            assert result["intent"] == expected_intent, \
                f"Expected intent {expected_intent}, got {result['intent']}"

        # ── 快照处理 ──
        method = "route_scene"
        test_id = case["id"]
        if save_snapshots:
            save_snapshot(method, test_id, result, model="deepseek-chat")
        elif update_snapshots:
            save_snapshot(method, test_id, result, model="deepseek-chat")
        else:
            existing = load_snapshot(method, test_id)
            if existing:
                diffs = compare_snapshots(existing["output"], result)
                if diffs:
                    pytest.xfail(f"Snapshot changed for {test_id}: {diffs}")
```

- [ ] **Step 2: Run tests (should skip if no API key)**

Run: `pytest tests/test_deepseek_live.py -v -k "TestSceneRoutingLive" 2>&1 | head -20`
Expected: Tests skip with "DEEPSEEK_API_KEY not set" or run with real results.

- [ ] **Step 3: Commit**

```bash
git add tests/test_deepseek_live.py
git commit -m "feat: add TestSceneRoutingLive with 14 parametrized cases"
```

---

## Task 18: Test runners — TestScoringLive + TestMatchJDLive

**Files:**
- Modify: `tests/test_deepseek_live.py` (add two classes)

- [ ] **Step 1: Write TestScoringLive**

```python
class TestScoringLive:
    """真机验证：候选人评分 — 30 道题."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("case", load_yaml_cases("score_candidate_cases.yaml"),
                             ids=lambda c: c["id"])
    async def test_score_candidate(self, case, deepseek_provider, resumes, jds,
                                   save_snapshots, update_snapshots):
        resume_data = resumes[case["input"]["resume_id"]]
        jd_data = jds[case["input"]["jd_id"]]

        result = await deepseek_provider.score_candidate(
            resume=resume_data,
            jd=jd_data,
            stage=case["input"]["stage"],
            conversation=case["input"].get("conversation", []),
        )

        # 结构验证
        assert "score" in result
        assert 0 <= result["score"] <= 100
        assert isinstance(result.get("reasons", []), list)
        assert isinstance(result.get("highlights", []), list)
        assert isinstance(result.get("concerns", []), list)

        # 语义验证
        validate = case.get("validate", {})
        if min_score := validate.get("min_score"):
            assert result["score"] >= min_score
        if max_score := validate.get("max_score"):
            assert result["score"] <= max_score

        # 快照
        if save_snapshots:
            save_snapshot("score_candidate", case["id"], result)
```

- [ ] **Step 2: Write TestMatchJDLive** (12 cases, same pattern)

- [ ] **Step 3: Commit**

```bash
git add tests/test_deepseek_live.py
git commit -m "feat: add TestScoringLive (30 cases) + TestMatchJDLive (12 cases)"
```

---

## Task 19: TestResponseLive — with Judge evaluation

**Files:**
- Modify: `tests/test_deepseek_live.py` (add one class)

- [ ] **Step 1: Write TestResponseLive**

```python
class TestResponseLive:
    """真机验证：回复生成 — 12 道题（含 Judge 严格评估）."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("case", load_yaml_cases("generate_response_cases.yaml"),
                             ids=lambda c: c["id"])
    async def test_generate_response(self, case, deepseek_provider, judge_provider,
                                     save_snapshots, update_snapshots):
        inp = case["input"]
        rubric = case.get("rubric", {})

        response = await deepseek_provider.generate_response(
            scene=inp["scene"],
            candidate_name=inp["candidate_name"],
            stage=inp["stage"],
            tool_results=inp.get("tool_results", {}),
            scores=inp.get("scores", {}),
            template=str(inp.get("template", {})),
        )

        # 基础验证
        assert isinstance(response, str)
        assert len(response) > 0

        # Judge 严格评估
        from judge.rubric import get_response_rubric
        full_rubric = get_response_rubric(inp["scene"])
        if rubric:
            full_rubric.update(rubric)

        verdict = await judge_provider.evaluate_response(
            response=response,
            scene=inp["scene"],
            stage=inp["stage"],
            candidate_name=inp["candidate_name"],
            rubric=full_rubric,
        )

        # Judge 阈值验证
        assert verdict.score >= 60, \
            f"Judge score {verdict.score} < 60. Issues: {verdict.issues}"
        assert verdict.dimensions_pass_rate >= 0.75, \
            f"Dimensions pass rate {verdict.dimensions_pass_rate} < 0.75"

        # 快照（含 judge 裁决）
        snapshot_out = {"response": response, "judge_verdict": {
            "verdict": verdict.verdict,
            "score": verdict.score,
            "dimensions": {k: {"pass": v.pass_, "reason": v.reason}
                           for k, v in verdict.dimensions.items()},
        }}
        if save_snapshots:
            save_snapshot("response", case["id"], snapshot_out,
                          judge_verdict=snapshot_out["judge_verdict"])
```

- [ ] **Step 2: Commit**

```bash
git add tests/test_deepseek_live.py
git commit -m "feat: add TestResponseLive with Judge evaluation (12 cases)"
```

---

## Task 20: TestSummaryLive + full suite verification

**Files:**
- Modify: `tests/test_deepseek_live.py` (add one class)

- [ ] **Step 1: Write TestSummaryLive** — 3 cases, structure validation only

- [ ] **Step 2: Verify existing 73 tests still pass**

Run: `pytest tests/ -m "not slow" -q`
Expected: 73 passed (existing tests unaffected)

- [ ] **Step 3: Count live test cases**

Run: `pytest tests/test_deepseek_live.py --collect-only -q 2>&1 | tail -3`
Expected: ~71 tests collected

- [ ] **Step 4: Commit**

```bash
git add tests/test_deepseek_live.py
git commit -m "feat: add TestSummaryLive and complete 71-question test suite"
```

---

## Task 21: First snapshot generation

**Files:**
- Create: `tests/test_data/snapshots/` (71 JSON files)

- [ ] **Step 1: Generate initial snapshots**

Run: `pytest -m "slow" tests/test_deepseek_live.py --save-snapshots -v 2>&1 | tail -30`
Expected: 71 passed (if API key set) or skip (if not)

- [ ] **Step 2: Verify snapshot files exist**

Run: `find tests/test_data/snapshots -name "*.json" | wc -l`
Expected: Up to 71 files

- [ ] **Step 3: Verify snapshots are valid JSON**

Run: `python -c "import json; from pathlib import Path; [json.load(open(p)) for p in Path('tests/test_data/snapshots').rglob('*.json')]; print('All valid JSON')"`
Expected: `All valid JSON`

- [ ] **Step 4: Commit snapshots**

```bash
git add tests/test_data/snapshots/
git commit -m "test: add initial DeepSeek live test snapshots (71 cases)"
```

---

## Verification Checklist

- [ ] `pytest -m "not slow" -q` → 73 passed (existing tests unaffected)
- [ ] `pytest -m "slow" tests/test_deepseek_live.py --collect-only -q` → ~71 cases collected
- [ ] `pytest -m "slow" tests/test_deepseek_live.py --save-snapshots` → generates valid JSON snapshots
- [ ] `pytest -m "slow" tests/test_deepseek_live.py` → compares against existing snapshots
- [ ] `pytest -m "slow" tests/test_deepseek_live.py --update-snapshots` → overwrites snapshots
- [ ] `pytest tests/test_judge.py -m "not slow"` → 7 PASS (unit tests for judge engine)
- [ ] All snapshot JSON files are valid, parseable, and git-tracked
