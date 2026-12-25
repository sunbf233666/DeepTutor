"""The worked examples form a curriculum, independently from imported exam images."""

from fractions import Fraction
import json
import re

import pytest

from deeptutor.services.practice import tutor_guides as guides
from deeptutor.services.practice import tutor_plan, tutor_topics
from deeptutor.services.practice.exam_schema import CURRICULUM
from deeptutor.services.practice.tutor_coach import numeric_answer
from deeptutor.services.practice.tutor_dialogue import _local_answer
from deeptutor.services.practice.tutor_lessons import lesson_for
from deeptutor.services.practice.tutor_vault_pages import _worked_examples


def test_each_topic_has_a_complete_independent_lesson():
    topics = {n for _, _, _, names in CURRICULUM for n in names.split()}
    assert set(guides.GUIDES) == topics
    assert len(guides.CORE) + len(guides.ADVANCED) + len(guides.SEQUENCES) + len(
        guides.CONICS
    ) == len(topics)
    for topic, methods in guides.GUIDES.items():
        titles = {g.title for g in methods}
        assert len(methods) == len(titles) >= 1
        assert set(titles) <= set(guides.keywords(topic))
        for g in methods:
            assert len(g.title) <= 120
            assert len(g.formulas) >= 2 and len(g.steps) >= 3, g.title
            assert g.problem != g.check.prompt
            for field in (g.title, g.cue, *g.formulas, g.problem, *g.steps, g.trap, *g.check):
                assert field.strip() and field.count("$") % 2 == 0, (topic, g.title, field)
                assert not re.search(r"[\x00-\x1f]|</?[a-zA-Z][^$>]*>", field.split("$")[0]), field
            answer = numeric_answer(g.check.answer)
            assert answer is not None, (g.title, g.check)
            assert guides.evaluate(topic, g.title, str(answer)) == {
                "correct": True,
                "feedback": g.check.why,
            }
            assert not guides.evaluate(topic, g.title, str(answer + 1))["correct"]


def test_self_check_keys_are_not_returned_or_shared():
    card = lesson_for("数列求和")
    safe = json.dumps(card, ensure_ascii=False)
    assert '"answer"' not in safe and '"why"' not in safe
    first = guides.GUIDES["数列求和"][0]
    assert first.check.why not in safe
    card["guides"][0]["steps"].clear()
    assert lesson_for("数列求和")["guides"][0]["steps"]
    assert lesson_for("自建知识点")["guides"] == []
    with pytest.raises(ValueError):
        guides.evaluate("数列求和", first.title, "6/0")
    with pytest.raises(ValueError):
        guides.evaluate("其他", first.title, "4")
    assert numeric_answer("－３／５") == Fraction(-3, 5)


@pytest.mark.parametrize(
    "query, topic, method",
    [
        ("数列错位相减", "数列求和", "错位相减"),
        ("x2^x", "数列求和", "错位相减"),
        ("x × 2^{x} 怎样求和", "数列求和", "错位相减"),
        ("裂项相消", "数列求和", "裂项"),
        ("求离心率公式", "离心率", "方程"),
        ("渐近线求离心率", "离心率", "渐近线"),
        ("前n项和最值", "前n项和", "最值"),
        ("点差法", "直线与圆锥曲线", "点差法"),
    ],
)
def test_method_search_in_onboarding_and_chat(query, topic, method):
    course = {
        name: {"name": name, "chapter": "测试章节", "lesson": lesson_for(name)}
        for name in guides.GUIDES
    }
    assert tutor_plan.choose_start(3, "高三，想学" + query, list(course.values())) == topic
    selected, warning = tutor_topics.infer_topic(query, course, course["排列"], saving=False)
    assert not warning and selected["name"] == topic
    answer = _local_answer(selected, query)
    assert method in answer and "自己试试" in answer


def test_sum_derivation_and_eccentricity_present_in_the_vault():
    text = "\n".join(_worked_examples("数列求和"))
    assert r"\sum_{k=1}^{n}k\,2^k" in text
    assert r"(n-1)2^{n+1}+2" in text
    assert "> [!success]-" in text
    assert "98" in text
    for n in range(1, 21):
        assert sum(k * 2**k for k in range(1, n + 1)) == (n - 1) * 2 ** (n + 1) + 2
    ellipse = "\n".join(_worked_examples("离心率"))
    assert r"e=\frac ca" in ellipse
    for keyword in ("半焦距", "双曲线", "抛物线", "渐近线", "范围"):
        assert keyword in ellipse
