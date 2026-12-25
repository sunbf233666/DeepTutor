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
    assert len(topics) == 141
    assert set(guides._MORE) == topics - set(guides.CONICS) - set(guides.SEQUENCES)
    assert sum(map(len, guides._MORE.values())) == 310
    assert len(guides.CORE) + len(guides.ADVANCED) + len(guides.SEQUENCES) + len(
        guides.CONICS
    ) == len(topics)
    for topic, methods in guides.GUIDES.items():
        titles = {g.title for g in methods}
        assert len(methods) == len(titles) >= 2
        if topic in guides._MORE:
            assert len(methods) >= 3 and len(guides._MORE[topic]) >= 2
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
        ("极化恒等式", "向量数量积", "极化恒等式"),
        ("判别式求值域", "函数最值", "方程有实根"),
        ("三角五点法", "三角函数图象", "相位"),
        ("复数旋转", "复数四则运算", "旋转"),
        ("分层随机抽样", "平均数", "分层"),
        ("斜线与射影", "线面角", "垂足"),
        ("圆与直线判别式", "直线与圆的位置关系", "判别式"),
        ("逐次求导", "导数与单调性", "导函数"),
        ("隔板法", "组合", "隔板"),
        ("二项分布众数", "二项分布", "最可能"),
        ("数列错位相减", "数列求和", "错位相减"),
        ("x2^x", "数列求和", "错位相减"),
        ("x²·2ˣ", "数列求和", "二次错位相减"),
        ("同除指数幂", "递推数列", "同除指数幂"),
        ("共焦点离心率", "离心率", "共焦点"),
        ("弦过定点", "直线与圆锥曲线", "定点问题"),
        ("x × 2^{x} 怎样求和", "数列求和", "错位相减"),
        ("裂项相消", "数列求和", "裂项"),
        ("裂项", "数列求和", "裂项"),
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


def test_recalculate_all_sequence_and_conic_checks_from_the_problem_data():
    """Use the raw inputs and a different path where possible, not stored explanations."""
    from math import isqrt, prod

    def square_root(n):
        result = isqrt(int(n))
        assert result**2 == n
        return result

    # Compute the next term by iterating the original recurrence.
    def term(first, n, rule):
        current = first
        for k in range(1, n):
            current = rule(k, current)
        return current

    def total(n):
        return 3 * n**2 + 1

    def ratio(n):
        return Fraction(n**2, 2**n)

    def eccentricity(a, b):
        return Fraction(square_root(a * a + b * b), a)

    triangle_hypotenuse = 2 * square_root(100 - 36)
    expected = {
        "数列求和": (
            sum(k * 2**k for k in range(1, 7)),
            sum((2 * k - 1) * 2 ** (k - 1) for k in range(1, 5)),
            sum(Fraction(1, (2 * k - 1) * (2 * k + 1)) for k in range(1, 6)),
            square_root(35 + 1) - 1,
            Fraction(len(range(3, 18)) * 6, 2),
            sum(k * (k + 1) for k in range(1, 7)),
            sum(k * 2**k for k in range(3, 6)),
            sum(k * k * 2**k for k in range(1, 5)),
        ),
        "数列通项": (Fraction((18 - 9) - (9 - 4), 2), (-1) ** 7 * (7 + 2)),
        "前n项和": (
            total(1) + total(4) - total(3),
            max(sum(17 - 4 * k for k in range(1, n + 1)) for n in range(1, 12)),
            term(4, 3, lambda _, v: Fraction(3 * v, 2)),
        ),
        "递推数列": (
            term(2, 6, lambda n, v: v + 3 * n),
            15 * prod(Fraction(n, n + 1) for n in range(1, 5)),
            term(1, 4, lambda _, v: 2 * v + 3),
            term(Fraction(1, 3), 5, lambda _, v: v / (1 + 2 * v)),
            term(2, 4, lambda n, v: 3 * v + 2 * 3**n),
            term((2, 3), 4, lambda _, v: (v[1], 4 * v[1] - 3 * v[0]))[1],
        ),
        "等差数列": (18 + (13 - 4) * Fraction(6 - 18, 10 - 4), 14 * Fraction(18, 2)),
        "等比数列": (
            next(q for q in range(-10, 11) if -3 * q**3 == 81),
            sum(Fraction(32, 2**k) for k in range(5)),
        ),
        "数列分组": (
            sum(k + 2**k for k in range(1, 5)),
            sum((-1) ** k * k for k in range(1, 22)),
            sum(abs(k - 4) for k in range(1, 10)),
            sum((2, -1, 4)[k % 3] for k in range(20)),
        ),
        "数列不等式": (
            sum(Fraction(1, k * (k - 1)) for k in range(3, 13)),
            next(n for n in range(1, 10) if ratio(n + 1) < ratio(n)),
        ),
        "离心率": (
            eccentricity(5, 12),
            square_root((8 * 5 // 4) ** 2 - 8**2),
            Fraction(1 + 5, 5 - 1),
            eccentricity(12, 5),
            Fraction(1 - Fraction(-1, 2), 2),
            Fraction(5 + 2, 5 - 2),
            Fraction(100, square_root(100 - 36)),
        ),
        "椭圆标准方程": (2 * square_root(10**2 - 8**2), Fraction(1, 6**2) + Fraction(1, 2**2)),
        "椭圆的几何性质": (
            square_root((-5 + 8) ** 2 + 36 * (1 - Fraction(25, 100))),
            Fraction(20**2 - triangle_hypotenuse**2, 4),
            Fraction(2 * 25, 13),
        ),
        "双曲线标准方程": (square_root(13**2 - 5**2), 2**2 - Fraction(3**2, 3**2)),
        "双曲线的几何性质": (
            square_root((-9 + 5) ** 2 + 16 * (9**2 // 9 - 1)),
            Fraction(4 * (9 + 25) - 6**2, 4),
        ),
        "双曲线渐近线": (-Fraction(4, 25), Fraction(4, 2)),
        "抛物线定义": (square_root((-4 + 5) ** 2 + (-20) * (-4)), abs(7 - 2) + abs(2 - (-2))),
        "抛物线标准方程": (Fraction(-60, 3 * 4), 4 * Fraction(18, 4)),
        "直线与圆锥曲线": (
            Fraction(-8, 5 * 2),
            Fraction(-4 * 2, 16 * 1),
            4 - Fraction(8, 2 * 4) * 2,
            -4 * 2,
            Fraction(24, 8),
            16 * (1 - Fraction(1, 4)),
        ),
        "轨迹方程": (Fraction(9 - (-1), 2), Fraction(square_root(36), 2)),
        "解析几何最值": (
            square_root((4 * 3) ** 2 + 5**2),
            min(5, 3),
            Fraction(square_root(144 // 9) * square_root(144 // 16), 2),
        ),
    }
    assert expected.keys() == (guides.CONICS | guides.SEQUENCES).keys()
    for name, checks in expected.items():
        for guide, answer in zip(guides.GUIDES[name], checks, strict=True):
            assert numeric_answer(guide.check.answer) == answer, guide.title


def test_advanced_sum_formulas_and_parameters():
    from math import comb

    for n in range(1, 21):
        square_sum = sum(k * k * 2**k for k in range(1, n + 1))
        assert square_sum == (n * n - 2 * n + 3) * 2 ** (n + 1) - 6
        for m in range(1, n + 1):
            assert sum(k * 2**k for k in range(m, n + 1)) == (n - 1) * 2 ** (n + 1) - (m - 2) * 2**m
        for q in (Fraction(-2), Fraction(1, 2), Fraction(2), Fraction(3)):
            assert (
                sum(k * q ** (k - 1) for k in range(1, n + 1))
                == (1 - (n + 1) * q**n + n * q ** (n + 1)) / (1 - q) ** 2
            )
    for topic, prefix, answer in [
        ("三角形面积", "定角定周长", (18 // 3) ** 2),
        ("二项展开式系数", "奇偶项和", sum(comb(4, i) * 2**i for i in (1, 3))),
        ("导数与单调性", "分离参数", 2),
    ]:
        guide = next(g for g in guides.GUIDES[topic] if g.title.startswith(prefix))
        assert numeric_answer(guide.check.answer) == answer
