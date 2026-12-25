"""Recalculate the elective challenge, its repair and both complete transfers."""

from fractions import Fraction as F
from itertools import product
from math import comb, isqrt, prod
import re

import pytest

from deeptutor.services.practice import tutor_repairs, tutor_step_evidence
from deeptutor.services.practice.exam_schema import CURRICULUM
from deeptutor.services.practice.tutor_challenge_elective import (
    DRILLS,
    LINKS,
    MISTAKES,
    REPAIRS,
    SAMPLES,
    WORKINGS,
)
from deeptutor.services.practice.tutor_coach import _pending, _verified, numeric_answer
from deeptutor.services.practice.tutor_guides import GUIDES


def _sqrt(x):
    x = F(x)
    root = F(isqrt(x.numerator), isqrt(x.denominator))
    assert root**2 == x
    return root


def _intersect_ray(weights, remaining=False):
    # Set the three basis vectors to the coordinate unit vectors.
    t = F(1, sum(weights))
    assert sum(t * weight for weight in weights) == 1
    return (1 - t if remaining else t / (1 - t)), t


def _pyramid(a, b, c):
    # Direct point-to-plane distance for x/a + y/b + z/c = 1. Heron's
    # identity using squared side lengths checks the independent area key.
    h = 1 / _sqrt(F(1, a * a) + F(1, b * b) + F(1, c * c))
    u, v, w = a * a + b * b, a * a + c * c, b * b + c * c
    return h, _sqrt(4 * u * v - (u + v - w) ** 2) / 4


def _contact(radius, center, point, squared=True):
    dist = _sqrt(sum((p - c) ** 2 for c, p in zip(center, point, strict=True)))
    tangent_sq = dist**2 - radius**2
    assert tangent_sq > 0
    # Similar triangles give half the chord length. Derive its distance
    # to the center separately using the radius and that half length.
    half_sq = radius**2 * tangent_sq / dist**2
    return (4 * half_sq if squared else 2 * _sqrt(half_sq)), _sqrt(radius**2 - half_sq)


def _inner_chord(radius, offset, ratio=None, first=None):
    # Search for admissible whole lengths and ensure every prescribed
    # ratio can actually occur in this circle.
    pairs = [
        (u, v)
        for u, v in product(range(1, 2 * radius), repeat=2)
        if u + v <= 2 * radius
        and u * v == radius**2 - offset**2
        and (F(u, v) == ratio if ratio is not None else u == first)
    ]
    ((u, v),) = pairs
    return u + v, u * v


def _cubic_intersection(a, b, c, d, at, slope=False):
    def f(x):
        return ((a * x + b) * x + c) * x + d

    def derivative(x):
        return 3 * a * x**2 + 2 * b * x + c

    (other,) = [x for x in range(-20, 21) if x != at and f(x) == f(at) + derivative(at) * (x - at)]
    return (derivative(other) if slope else f(other)), other


def _extrema(a, b, d, height):
    # Enumerate candidate stationary pairs; evaluate the original cubic
    # directly rather than reusing the h-cubed identity from the lesson.
    pairs = []
    for left in range(-10, 11):
        coefficient = -3 * a * left**2 - 2 * b * left
        for right in range(left + 1, 12):
            if 3 * a * right**2 + 2 * b * right + coefficient:
                continue
            values = [a * x**3 + b * x**2 + coefficient * x + d for x in (left, right)]
            if abs(values[1] - values[0]) == height:
                pairs.append((coefficient, F(right - left, 2)))
    (pair,) = pairs
    return pair


def _allocations(total, minima, constrained, limit):
    counts = [0, 0]
    for split in product(*(range(low, total + 1) for low in minima)):
        if sum(split) == total:
            counts[split[constrained] > limit] += 1
    return tuple(counts)


def _weighted(n, constant, linear, checkpoint):
    coeffs = [comb(n, k) * constant ** (n - k) * linear**k for k in range(n + 1)]
    total = sum(k * k * value for k, value in enumerate(coeffs))
    first = sum(k * value for k, value in enumerate(coeffs))
    second = sum(k * (k - 1) * value for k, value in enumerate(coeffs))
    return total, {"first": first, "second": second, "factor": F(total - second, first)}[checkpoint]


def _modes(n, p, k, aggregate=sum):
    probabilities = [comb(n, x) * p**x * (1 - p) ** (n - x) for x in range(n + 1)]
    assert sum(probabilities) == 1
    modes = [x for x, value in enumerate(probabilities) if value == max(probabilities)]
    assert len(modes) == 2
    return aggregate(modes), probabilities[k + 1] / probabilities[k]


def _clubs(population, a_share, b_given_a, a_given_b, only_b=False):
    # Reconstruct feasible integer counts rather than rearranging the equations.
    ((both, b),) = [
        (both, b)
        for b in range(1, population + 1)
        for both in range(1, min(b, int(population * a_share)) + 1)
        if F(both, b) == a_given_b and both / (population * a_share) == b_given_a
    ]
    neither = population - int(population * a_share) - b + both
    assert neither >= 0
    return F(b - both if only_b else neither, population), F(b, population)


def _stats(xs, ys, index=None):
    n = len(xs)
    assert n == len(ys)
    u = n * sum(x * x for x in xs) - sum(xs) ** 2
    v = n * sum(y * y for y in ys) - sum(ys) ** 2
    w = n * sum(x * y for x, y in zip(xs, ys, strict=True)) - sum(xs) * sum(ys)
    if index is None:
        return w / _sqrt(u * v), F(w, n)
    slope = F(w, u)
    intercept = (sum(ys) - slope * sum(xs)) / n
    residuals = [y - slope * x - intercept for x, y in zip(xs, ys, strict=True)]
    assert sum(residuals) == sum(x * e for x, e in zip(xs, residuals, strict=True)) == 0
    return residuals[index], slope


# Pairs correspond to (drill, repair), (transfer 1, work 1), (transfer 2, work 2).
_EXPECTED = {
    -641: (_intersect_ray((2, 3, 1)), _intersect_ray((4, 1, 3)), _intersect_ray((3, -2, 4), True)),
    -642: (_pyramid(2, 4, 6), _pyramid(2, 3, 5), _pyramid(3, 4, 7)),
    -643: (
        _contact(9, (1, -2), (10, 10)),
        _contact(8, (0, 0), (8, -6), False),
        _contact(4, (-3, 2), (5, 2)),
    ),
    -644: (_inner_chord(13, 7, F(5, 6)), _inner_chord(10, 4, first=7), _inner_chord(8, 4, F(1, 3))),
    -645: (
        _cubic_intersection(1, -6, 2, 5, 1),
        _cubic_intersection(2, -6, 1, 1, -1),
        _cubic_intersection(1, 3, -4, 0, 1, True),
    ),
    -646: (_extrema(1, -6, 1, 4), _extrema(3, -9, 5, 96), _extrema(-2, 0, 7, 216)),
    -647: (
        _allocations(13, (2, 3, 1, 0), 0, 5),
        _allocations(14, (2, 1, 2, 0), 0, 5),
        _allocations(10, (1, 2, 1), 1, 4),
    ),
    -648: (
        _weighted(5, 1, 2, "factor"),
        _weighted(6, 1, 1, "second"),
        _weighted(4, 2, -1, "first"),
    ),
    -649: (_modes(11, F(1, 3), 3), _modes(7, F(3, 8), 1), _modes(9, F(2, 5), 4, prod)),
    -650: (
        _clubs(30, F(1, 3), F(3, 5), F(2, 5)),
        _clubs(20, F(2, 5), F(1, 2), F(4, 5)),
        _clubs(18, F(1, 2), F(1, 3), F(3, 4), True),
    ),
    -651: (
        _stats([1, 2, 3, 4], [9, 5, 7, 3]),
        _stats([0, 1, 2, 3, 4], [1, 2, 4, 3, 5]),
        _stats([1, 2, 3, 4], [3, 2, 4, 1]),
    ),
    -652: (
        _stats([1, 2, 3, 4], [2, 5, 5, 8], 1),
        _stats([1, 2, 3], [2, 4, 9], 0),
        _stats([0, 2, 4, 6], [8, 4, 5, 3], 2),
    ),
}

_NEAR = {
    -641: "OP/PM=1/(2+3)=1/5",
    -642: "三个投影面积之和=4+6+12=22",
    -643: "半径与圆心到外点距离之比=9/15=3/5",
    -644: "PA×PB=13²-7²=120",
    -645: "B的横坐标=6-1-1=4",
    -646: "极大值与中心高度差=2h³",
    -647: "甲至少拿5个的分法数=C(7,3)=35",
    -648: "k²=k(k-1)+k",
    -649: "p₄/p₃=(11-3)/4×(1/3)/(2/3)=1",
    -650: "P(B)=(1/5)÷(2/5)=1/2",
    -651: "|各项离差乘积|之和=9/2+1/2+1/2+9/2=10",
    -652: "x关于y的回归直线的斜率=9/18=1/2",
}


def test_all_challenges_have_distinct_guide_links():
    ids = set(range(-652, -640))
    assert len(DRILLS) == len({q.title for q in DRILLS}) == len(ids)
    assert {q.id for q in DRILLS} == set(_EXPECTED) == set(_NEAR) == ids
    assert set(REPAIRS) == set(WORKINGS) == set(SAMPLES) == set(MISTAKES) == ids
    assert len({r.method for r in REPAIRS.values()}) == len(ids)
    assert len({s for s in SAMPLES.values()}) == len(ids)
    topics = {
        key
        for book, _, _, keys in CURRICULUM
        if book.startswith("选择性必修")
        for key in keys.split()
    }
    links = {}
    for topic, group in LINKS.items():
        for title, qid in group.items():
            assert qid not in links
            (method,) = [g for g in GUIDES[topic] if g.title.partition(" · ")[0] == title]
            links[qid] = (topic, method)
    assert set(links) == ids
    for q in DRILLS:
        topic, method = links[q.id]
        assert q.topics.split()[0] == topic
        assert set(q.topics.split()) <= topics
        assert not q.options and "$" not in q.text and "$" not in q.explanation
        r = REPAIRS[q.id]
        assert len(r.variants) == 2 and r.hint and r.reteach and r.step.why
        prompts = [
            q.text,
            method.problem,
            method.check.prompt,
            r.step.prompt,
            *(v.prompt for v in r.variants),
        ]
        assert len(prompts) == len(set(prompts))
        assert all(
            s.count("$") % 2 == 0
            for s in [*prompts, r.reteach, r.hint, r.step.why, *(v.why for v in r.variants)]
        )


@pytest.mark.parametrize("q", DRILLS, ids=lambda q: str(q.id))
def test_main_key_and_repair_recomputed(q):
    step = REPAIRS[q.id].step
    final, repair = _EXPECTED[q.id][0]
    assert q.answer == str(final)
    assert step.answer == str(repair)
    assert numeric_answer(step.answer) == repair != final == numeric_answer(q.answer)


@pytest.mark.parametrize("qid", _EXPECTED)
@pytest.mark.parametrize("index", (0, 1))
def test_both_transfer_keys_recomputed(qid, index):
    item = REPAIRS[qid].variants[index]
    labels, keys = WORKINGS[qid]
    label, key = labels[index], keys[index]
    final, working = _EXPECTED[qid][index + 1]
    assert item.answer == str(final) and key == str(working)
    assert numeric_answer(key) == working != final == numeric_answer(item.answer)
    assert 2 <= len(label) <= 80
    assert not re.search(r"[\x00-\x1f]|答案|应填|[=＝]", label)
    assert label not in item.prompt and item.why


@pytest.mark.parametrize("q", DRILLS, ids=lambda q: str(q.id))
def test_wrong_line_starts_one_repair_with_two_private_work_keys(q, monkeypatch):
    monkeypatch.setattr(tutor_step_evidence, "_MISTAKES", MISTAKES)
    monkeypatch.setattr(tutor_repairs, "DRILLS", REPAIRS)
    monkeypatch.setattr(tutor_repairs, "WORKINGS", WORKINGS)
    question = {**q._asdict(), "tags": q.topics.split(), "source": "drill", "kind": "填空题"}
    pending = _pending("请补充步骤", "")
    wrong = SAMPLES[q.id]
    result = tutor_step_evidence.refine(question, wrong, pending)
    assert result["verdict"] == "incorrect"
    assert result["feedback"] == MISTAKES[q.id][1]
    assert result["missed_step"] == {"quote": wrong, "source": "text", "topic": question["tags"][0]}
    plan = tutor_repairs.plan_for(question, result)
    assert plan and plan["quote"] == wrong and plan["can_score"]
    assert plan["step"] == REPAIRS[q.id].step._asdict()
    labels, keys = WORKINGS[q.id]
    for i, item in enumerate(plan["variants"]):
        assert item["work_label"] == labels[i]
        assert item["work_answer"] == keys[i]
        assert item["answer"] == REPAIRS[q.id].variants[i].answer
    for text in (
        _NEAR[q.id],
        q.answer,
        wrong.split("=")[-1],
        "答案：" + wrong,
        "不是" + wrong,
        wrong + "？",
        wrong + "\n" + _NEAR[q.id],
    ):
        assert tutor_step_evidence.refine(question, text, pending) == pending
    correct = _verified(question, q.answer)
    conflict = tutor_step_evidence.refine(question, wrong + "\n答案：" + q.answer, correct)
    assert conflict["verdict"] == "ungraded" and not conflict["evidence"]
