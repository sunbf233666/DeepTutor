"""Validate the independent grade 11 exercises and their exact local scoring."""

from collections import Counter
from fractions import Fraction
from math import comb, hypot, perm, sqrt
import re

import pytest

from deeptutor.services.practice.exam_schema import CURRICULUM
from deeptutor.services.practice.tutor_coach import assess_solution
from deeptutor.services.practice.tutor_drills import drills


def test_all_elective_topics_have_a_primary_drill():
    expected = {
        topic
        for book, _, _, names in CURRICULUM
        if book.startswith("选择性必修")
        for topic in names.split()
    }
    items = drills()
    counts = Counter(item["tags"][0] for item in items)
    assert set(counts) == expected
    assert all(
        counts[name] >= 3
        for name in ("等差数列", "等比数列", "椭圆标准方程", "离心率", "导数与单调性", "切线方程")
    )
    for field in ("id", "text", "title"):
        assert len({item[field] for item in items}) == len(items)
    for item in items:
        assert -199 <= item["id"] <= -1
        assert item["title"] and item["text"] and item["explanation"]
        assert set(item["tags"]) <= expected
        assert len(item["tags"]) == len(set(item["tags"]))
        if item["kind"] == "单选题":
            assert len(item["options"]) == len(set(item["options"])) == 4
            assert all(option.strip() for option in item["options"])
            assert re.fullmatch("[A-D]", item["answer"])
        else:
            assert item["kind"] == "填空题" and item["options"] == []
            assert str(Fraction(item["answer"])) == item["answer"]


def test_catalog_changes_do_not_leak_across_learners():
    snapshot = drills()
    copy = drills()
    first = next(item for item in copy if item["id"] == -1)
    first["tags"].clear()
    first["options"].clear()
    first.pop("answer")
    first.pop("explanation")
    assert drills() == snapshot


@pytest.mark.asyncio
async def test_every_drill_can_be_scored_without_a_model():
    for item in drills():
        choice = item["kind"] == "单选题"
        expected = item["answer"]
        if choice:
            attempts = [(letter, letter == expected) for letter in "ABCD"]
        else:
            key = Fraction(expected)
            attempts = [
                (expected, True),
                (f"{key.numerator * 3}/{key.denominator * 3}", True),
                (str(key + 1), False),
            ]
        for answer, correct in attempts:
            review = await assess_solution(question=item, solution=f"解题过程\n答案：{answer}")
            assert review["source"] == "verified", item["id"]
            assert review["verdict"] == ("correct" if correct else "incorrect")
            assert review["evidence"] == {item["tags"][0]: float(correct)}
            assert item["explanation"] in review["steps"]


def test_recompute_numeric_keys_and_check_choice_order():
    # A letter alone can still validate against the grader after a distractor
    # is moved. Check the mathematical content at that position as well.
    answers = {
        -row["id"]: row["options"]["ABCD".index(row["answer"])]
        if row["options"]
        else Fraction(row["answer"])
        for row in drills()
    }
    dice = [i for i in range(1, 7) for j in range(1, 7) if i + j == 8]
    expected = {
        1: str(5 + 5 * 3),
        2: 14 + (10 - 3) * Fraction(-1 - 14, 8 - 3),
        3: sum(range(9, 52, 3)),
        4: str(3 * (-2) ** 3).replace("-", "−"),
        5: sum(Fraction(96, 2**k) for k in range(1, 5)),
        6: 6 // (-2) + 6 * (-2) ** 2,
        7: "(0,4) 与 (0,−4)",
        8: sqrt(13**2 - 5**2),
        9: sqrt((12 / 5) ** 2 / (1 - 9 / 25)),
        10: Fraction(6, 10),
        11: str(Fraction(int(hypot(12, 5)), 12)),
        12: Fraction(7 - 1, 7 + 1),
        13: "(−2,2)",
        14: 0,
        15: 5 - (-3),
        16: "y＝4x−9",
        17: 2**3 + 2 - 2 * 13,
        18: 4 * (-3),
        19: 2 * 3 - 3,
        20: 60,
        21: Fraction(4, 5),
        22: "120°",
        23: (2 * 3 + 3 + 2 * 3) / hypot(2, 1, 2),
        24: "x＝−2",
        25: Fraction(1 - 7, 5 + 3),
        26: 45,
        27: abs(5 * 2 + 12 * 6 + 9) / hypot(5, 12),
        28: hypot(7 + 5, -3 - 2),
        29: sqrt(3**2 + 4**2 + 11),
        30: 1,
        31: "3x＋4y＝36",
        32: 2 * sqrt(169 - 25),
        33: "内切",
        34: 13 - sqrt(169 - 25),
        35: "x²/36−y²/64＝1",
        36: 6 + 2 * 4,
        37: Fraction(7, 4),
        38: 8 + 12 / 4,
        39: "x²＝−20y",
        40: 6 / 2,
        41: "3x＋y＝4",
        42: hypot(3 * 4, 4 * 4),
        43: "aₙ＝n²＋3",
        44: 6 + (3 * 5**2 - 5 + 4) - (3 * 4**2 - 4 + 4),
        45: 2 * (2 * (2 * 3 - 1) - 1) - 1,
        46: sum(Fraction(1, (k + 1) * (k + 2)) for k in range(1, 9)),
        47: next(n for n in range(1, 10) if 2**n - 3 * n > 10),
        48: sum((-1) ** (n - 1) * n for n in range(1, 18)),
        49: 4 * 3 * (3 - 1) ** 3,
        50: 1 - 6 + 9 + 2,
        51: max(x**3 - 3 * x + 2 for x in (-1, 1, 3)),
        52: "1＋ln 2",
        53: 3 + 4 + 2,
        54: 3 * 4 * 2,
        55: perm(6, 3),
        56: comb(8, 2),
        57: f"{comb(6, 2) * 2**2}x⁴",
        58: comb(5, 2) * 2**2 * (-1) ** 3,
        59: Fraction(sum(i % 2 == 0 for i in dice), len(dice)),
        60: Fraction(2, 5) * Fraction(9, 10) + Fraction(3, 5) * Fraction(4, 5),
        61: Fraction(2, 3) * (1 - Fraction(1, 4)),
        62: Fraction(6 + 2 * 2 - 4, 4),
        63: "P(X＜9)",
        64: comb(3, 2) * Fraction(2, 3) ** 2 * Fraction(1, 3),
        65: 50 - (48 - 29),
        66: "只在 0.05 水平下拒绝原假设",
    }
    for number, result in expected.items():
        assert answers[number] == result, number
