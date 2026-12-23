"""Independent answer checks and offline grading for the grade 12 review set."""

from fractions import Fraction
from itertools import combinations, product
from math import comb, gcd, isqrt
from unittest.mock import AsyncMock

import pytest

from deeptutor.services.practice import tutor_runtime
from deeptutor.services.practice.exam_schema import CURRICULUM
from deeptutor.services.practice.tutor_coach import assess_solution
from deeptutor.services.practice.tutor_review_drills import review_drills


def test_durable_ids_follow_the_supplementary_curriculum_and_no_other_grade():
    topics = [
        name for book, _, _, names in CURRICULUM if book == "拓展与旧教材" for name in names.split()
    ]
    rows = review_drills()
    assert len(topics) == len(rows) == 13
    assert {q["id"]: q["tags"][0] for q in rows} == {
        -401 - i: topic for i, topic in enumerate(topics)
    }
    assert len({q["title"] for q in rows}) == len({q["text"] for q in rows}) == len(rows)
    for q in rows:
        assert set(q) == {"id", "title", "text", "kind", "tags", "options", "answer", "explanation"}
        assert q["title"].strip() and q["text"].strip() and q["explanation"].strip()
        assert set(q["tags"]) <= set(topics) and len(set(q["tags"])) == len(q["tags"])
        if q["kind"] == "单选题":
            assert len(q["options"]) == len(set(q["options"])) == 4
            assert q["answer"] in tuple("ABCD")
        else:
            assert q["kind"] == "填空题" and q["options"] == []
            assert str(Fraction(q["answer"])) == q["answer"]


def test_redacting_an_answer_does_not_change_the_catalog():
    rows = review_drills()
    expected = review_drills()
    rows[0]["tags"].clear()
    rows[0]["options"].clear()
    rows[0].pop("answer")
    rows[0].pop("explanation")
    assert review_drills() == expected


def _minimum_stacks():
    # Front-left, front-right, back-left, back-right. All four cells are occupied.
    return min(
        a + b + c + d
        for a, b, c, d in product(range(1, 4), repeat=4)
        if (max(a, c), max(b, d)) == (3, 2) and (max(a, b), max(c, d)) == (2, 3)
    )


def _linear_maximum():
    # Intersect all pairs of boundary lines, keeping only feasible vertices.
    bounds = [(-1, 0, 0), (0, -1, 0), (1, 2, 10), (2, 1, 11)]
    values = []
    for (a, b, c), (d, e, f) in combinations(bounds, 2):
        det = a * e - b * d
        if det:
            x, y = Fraction(c * e - b * f, det), Fraction(a * f - c * d, det)
            if all(left * x + right * y <= limit for left, right, limit in bounds):
                values.append(4 * x + 5 * y)
    return max(values)


def _shifted_value():
    # Iterate the stated reflection instead of assuming the period from the key.
    value = -4
    for _ in range(2, 2027, 3):
        value = 2 - value
    return value


def _midpoint_threshold():
    # A midpoint is a lattice point iff the pair has equal residues in both axes.
    residues = list(product(range(2), repeat=2))
    for size in range(2, 6):
        if all(
            any((x + u) % 2 == (y + v) % 2 == 0 for (x, y), (u, v) in combinations(points, 2))
            for points in product(residues, repeat=size)
        ):
            return size
    raise AssertionError("No midpoint guarantee")


def test_recompute_numeric_results_including_the_actual_selected_options():
    actual = {}
    for q in review_drills():
        choices = q["options"]
        answer = choices["ABCD".index(q["answer"])] if choices else q["answer"]
        actual[q["id"]] = Fraction(answer.replace("−", "-"))

    # For -408 take A at the origin, B=(10,0), C=(0,15), D=(4,0), E=(0,6).
    # The small triangle has area 12 and AD/DB=2/3. Compute the trapezoid directly.
    vertices = [(4, 0), (10, 0), (0, 15), (0, 6)]
    area_twice = sum(
        x * v - y * u for (x, y), (u, v) in zip(vertices, vertices[1:] + vertices[:1], strict=True)
    )
    expected = {
        -401: _minimum_stacks(),
        -402: sum(0 < y < x and x + y <= 5 for x, y in product(range(6), repeat=2)),
        -403: _linear_maximum(),
        -404: sum(abs(x - 1) + abs(x - 5) < 8 for x in range(-7, 14)),
        # The quadratic decreases on [1,3], since 2x−8 < 0 there.
        -405: min(x**2 - 8 * x + 18 for x in (1, 3)),
        # Nonpositive discriminant in a requires k² ≤ 4·4·9.
        -406: isqrt(4 * 4 * 9),
        -407: _shifted_value(),
        -408: Fraction(area_twice, 2),
        -409: Fraction(isqrt(25**2 - 7**2) - isqrt(25**2 - 15**2), 10),
        -410: sum(a * b for a, b in zip((1, -2, 1), (-1, 1, 3), strict=True)),
        -411: sum(comb(4, i) * 2 ** (4 - i) * (-1) ** i for i in (1, 3)),
        -412: _midpoint_threshold(),
        # n=3 bounds the divisor by 8. Check every odd residue modulo 8.
        -413: gcd(*(n**2 - 1 for n in (3, 5, 7, 9))),
    }
    assert actual == expected


@pytest.mark.asyncio
async def test_local_grading_and_feedback_only_affect_the_primary_topic(monkeypatch):
    model = AsyncMock(side_effect=AssertionError("These exercises are fully offline"))
    monkeypatch.setattr(tutor_runtime, "complete", model)
    for q in review_drills():
        key = q["answer"]
        if q["options"]:
            attempts = [(option, key == option) for option in "ABCD"]
        else:
            value = Fraction(key)
            attempts = [
                (key, True),
                (f"{2 * value.numerator}/{2 * value.denominator}", True),
                (str(value + 1), False),
            ]
            if q["id"] == -409:
                attempts.append(("0.4", True))
        for value, correct in attempts:
            review = await assess_solution(question=q, solution=f"我的步骤\n答案：{value}")
            assert review["source"] == "verified"
            assert review["verdict"] == ("correct" if correct else "incorrect"), q["id"]
            assert review["evidence"] == {q["tags"][0]: float(correct)}
            assert q["explanation"] in review["steps"]
        unfinished = await assess_solution(question=q, solution="还在整理思路")
        assert unfinished["verdict"] == "ungraded" and not unfinished["evidence"]
    model.assert_not_called()
