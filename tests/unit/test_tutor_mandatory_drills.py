"""Content, mathematical cross-checks and local grading for the mandatory course."""

from collections import Counter
from fractions import Fraction
from itertools import product
from math import acos, atan, cos, degrees, hypot, log2, pi, radians, sin, sqrt, tan
from statistics import mean, median, pstdev

import pytest

from deeptutor.services.practice.exam_schema import CURRICULUM
from deeptutor.services.practice.tutor_coach import assess_solution
from deeptutor.services.practice.tutor_drills import drills
from deeptutor.services.practice.tutor_mandatory_drills import mandatory_drills


def test_mandatory_primary_coverage_and_stable_ids():
    mandatory = {
        topic
        for volume, _, _, topics in CURRICULUM
        if volume.startswith("必修")
        for topic in topics.split()
    }
    rows = mandatory_drills()
    counts = Counter(q["tags"][0] for q in rows)
    assert set(counts) == mandatory and len(mandatory) == 74
    assert counts["函数单调性"] >= 3
    assert all(q["id"] <= -201 for q in rows)
    both = drills() + rows
    for field in ("id", "title", "text"):
        assert len({q[field] for q in both}) == len(both)
    for q in rows:
        assert all(q[field].strip() for field in ("title", "text", "explanation"))
        assert len(set(q["tags"])) == len(q["tags"])
        assert set(q["tags"]) <= mandatory
        if q["kind"] == "单选题":
            assert q["answer"] in set("ABCD")
            assert len(q["options"]) == len(set(q["options"])) == 4
            assert all(option.strip() for option in q["options"])
        else:
            assert q["kind"] == "填空题" and not q["options"]
            assert str(Fraction(q["answer"])) == q["answer"]


def test_mutable_choices_and_tags_are_per_learner():
    before = mandatory_drills()
    item = next(q for q in mandatory_drills() if q["options"])
    item["tags"].clear()
    item["options"].clear()
    item.pop("answer")
    assert mandatory_drills() == before


def test_recalculate_all_numeric_answers():
    actual = {-q["id"]: Fraction(q["answer"]) for q in mandatory_drills() if not q["options"]}
    heights = [1, 5, 0, 4]
    temperatures = [-4, 2, 5, -3, 8, 1]
    known_values = {-3: 8}
    dice = list(product(range(1, 7), repeat=2))
    alpha = radians(37)
    expected = {
        201: sum({2, 5, 8, 11} & {1, 5, 7, 8}),
        202: len({2, 4, 6} | {3, 6, 9}),
        204: sum(1 for bits in product([0, 1], repeat=3) if not all(bits)),
        206: 18 + 16 - 27,
        210: sum((x + 2) * (x - 4) < 0 for x in range(-3, 6)),
        212: ((7 + 1) // 2) ** 2 + 3,
        213: (-1) ** 2 + 3 * 2 - 1,
        215: -7 + 0,
        216: max(9 - (x - 6) ** 2 for x in range(1, 5)),
        217: sum((a - 3) * (b - 3) < 0 for a, b in zip(heights, heights[1:])),
        218: known_values[2 * 2 - 7],
        219: (2 * 1 + 3) ** 2 - 1 - (2 * (1**2 - 1) + 3),
        220: Fraction(-6, 3) * 5,
        221: Fraction(8**2, 4),  # zero discriminant
        222: 27 ** (2 / 3) / 3,
        223: log2(12) + log2(6) - log2(9),
        224: 1 / sqrt(9),
        225: sum(10 - x**2 > 0 for x in range(-10, 11)),
        226: sum(x for x in range(-5, 10) if abs(2 * x - 5) == 3),
        227: 125 * Fraction(4, 5) ** 3,
        228: (sin(pi / 6) + cos(pi / 3)) / tan(pi / 4),
        229: -sqrt(1 - (4 / 5) ** 2),
        230: sin(radians(210)),
        231: cos(radians(75)) * cos(radians(15)) + sin(radians(75)) * sin(radians(15)),
        232: sin(2 * atan(3 / 4)),
        233: ((sin(alpha) + cos(alpha)) ** 2 - 1) / (sin(alpha) * cos(alpha)),
        235: (2 * pi / 4) / pi,
        237: hypot(3, -4) + 2,
        239: degrees(atan(-1) + pi),
        241: (5 - 1) + (-3 + 2),
        242: (-2 + 7) + (5 - 8),
        243: -3 * 5 + 4 * 2,
        244: Fraction(3 * 4, 2),
        245: degrees(acos(-6 / (3 * 4))),
        246: hypot(1 + 4, -9 - 3),
        248: 18 * sin(pi / 6) / sin(pi / 2),
        249: sqrt(5**2 + 8**2 - 2 * 5 * 8 * cos(pi / 3)),
        250: 7 * 12 * sin(radians(150)) / 2,
        251: cos(pi - acos(2 / 5)),
        252: (5 - 7j).imag,
        253: (4 + 2) - Fraction(-5 - 1, 2),
        254: ((7 + 1j) / (2 - 1j)).real,
        256: abs((2 - 3j) - (-6 + 3j)),
        257: 2 * 6 + 6,
        258: 2 * (8 * 5 + 5 * 3 + 3 * 8),
        259: Fraction(6 * 6 * 10, 3),
        262: 90,  # every direction in the plane is orthogonal to its normal
        263: 6 - 2,  # remove the two parallel faces
        264: hypot(3, 4, 12) / 2,
        265: mean([12] * 8 + [17] * 12),
        266: median([6, 9, 3, 8, 5, 10]),
        267: pstdev([1, 1, 7, 7]),
        268: max(temperatures) - min(temperatures),
        269: Fraction(32, 1000) * (25 - 15) * 200,
        270: mean([11, 15]),
        271: Fraction(sum(abs(a - b) == 1 for a, b in dice), len(dice)),
        272: Fraction(9, 240),
        273: len(list(product([0, 1], repeat=3))),
        274: Fraction(1, 3) * Fraction(1, 4) + Fraction(2, 3) * Fraction(3, 4),
        275: Fraction(6, 2),  # the left endpoint must be at or beyond the vertex
        276: 1**2 + 6 - 2 * 1,  # equality in the one-sided limit is allowed
    }
    assert actual.keys() == expected.keys()
    for number, value in expected.items():
        if isinstance(value, float):
            assert float(actual[number]) == pytest.approx(value, abs=1e-12), number
        else:
            assert actual[number] == value, number


def test_choice_keys_point_to_the_correct_option_text():
    selected = {
        -q["id"]: q["options"]["ABCD".index(q["answer"])]
        for q in mandatory_drills()
        if q["options"]
    }
    assert selected == {
        203: "{2,5}",  # remove the listed elements from 1..7
        205: "{0,2}",  # exclude the left endpoint and both roots of x²=1
        207: "充分不必要条件",  # n=6 rules out necessity
        208: "存在整数 n，使 n²＝9",  # n=-3
        209: "存在实数 x，使 f(x)＞4",  # negating ≤ must exclude equality
        211: "2−3a＞2−3b",
        214: "f(−2)＞f(0)＞f(3)",
        234: "(π/2,3)",  # the other inputs give 1, 1, -1
        236: "[π/2,3π/2]",  # the only interval where cosine stays nonpositive
        238: "π/6",  # smallest positive h satisfying 2h = π/3 mod 2π
        240: f"({2 * 2 - 3},{2 * -1 + 4})",
        247: "(−1,−1)",  # signed projection coefficient (2-4)/2
        255: "−2−5i",
        260: "CC₁",  # BC and AA₁ intersect AB, CD is parallel
        261: "A₁B₁",  # AB lies in the plane, CC₁ and DD₁ meet it
    }


@pytest.mark.asyncio
async def test_local_grader_accepts_equivalent_answers_and_rejects_distractors():
    for q in mandatory_drills():
        if q["options"]:
            trials = [(letter, letter == q["answer"]) for letter in "ABCD"]
        else:
            value = Fraction(q["answer"])
            trials = [
                (q["answer"], True),
                (f"{2 * value.numerator}/{2 * value.denominator}", True),
                (str(value + 1), False),
            ]
        for answer, correct in trials:
            result = await assess_solution(question=q, solution="答案：" + answer, use_ai=False)
            assert result["source"] == "verified", q["id"]
            assert result["verdict"] == ("correct" if correct else "incorrect"), q["id"]
            assert result["evidence"] == {q["tags"][0]: float(correct)}
            assert q["explanation"] in result["steps"]
