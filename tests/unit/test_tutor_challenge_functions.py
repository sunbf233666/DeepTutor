"""Recalculate all six numeric keys per exercise and check conservative feedback."""

from fractions import Fraction
from math import cos, isclose, log, pi, sin, sqrt

import pytest

from deeptutor.services.practice import tutor_step_evidence as evidence
from deeptutor.services.practice.tutor_challenge_functions import (
    DRILLS,
    LINKS,
    MISTAKES,
    REPAIRS,
    SAMPLES,
    WORKINGS,
)
from deeptutor.services.practice.tutor_coach import numeric_answer
from deeptutor.services.practice.tutor_guides_required_one import GUIDES

QUESTIONS = {q.id: q for q in DRILLS}
Z = range(-30, 31)


def verify(qid, original, step, first, second, work1, work2):
    repair = REPAIRS[qid]
    keys = (
        QUESTIONS[qid].answer,
        repair.step.answer,
        *(v.answer for v in repair.variants),
        *WORKINGS[qid][1],
    )
    for key, expected in zip(keys, (original, step, first, second, work1, work2), strict=True):
        assert numeric_answer(key) == Fraction(expected), (qid, key, expected)


def test_challenge_methods_are_linked_to_their_own_topics():
    ids = set(range(-612, -600))
    assert len(DRILLS) == len(ids)
    assert ids == set(QUESTIONS) == set(REPAIRS) == set(MISTAKES) == set(WORKINGS) == set(SAMPLES)
    linked = [qid for links in LINKS.values() for qid in links.values()]
    assert sorted(linked) == sorted(ids)
    prompts = set()
    for topic, links in LINKS.items():
        assert links.keys() <= {g.title.partition(" · ")[0] for g in GUIDES[topic]}
        for qid in links.values():
            q = QUESTIONS[qid]
            assert q.topics.split()[0] == topic
            assert not q.options and "$" not in q.text + q.explanation
            repair = REPAIRS[qid]
            labels, keys = WORKINGS[qid]
            assert len(repair.variants) == len(labels) == len(keys) == 2
            assert all(labels) and all((repair.method, repair.hint, repair.reteach))
            for v, intermediate in zip(repair.variants, keys, strict=True):
                assert numeric_answer(intermediate) != numeric_answer(v.answer)
            for prompt in [q.text, repair.step.prompt, *(v.prompt for v in repair.variants)]:
                assert prompt and prompt not in prompts
                prompts.add(prompt)


def test_each_required_value_can_be_matched():
    # Vertices and endpoints are integral for all the quadratics here.
    available = [y * y - 4 * y + 3 for y in range(1, 6)]
    first = [(y - 1) ** 2 + 2 for y in range(-2, 4)]
    second = [v * v - 6 * v + 12 for v in range(1, 7)]
    verify(
        -601,
        sum(
            a
            for a in Z
            if all(min(available) <= x * x - 2 * x + a <= max(available) for x in range(-1, 4))
        ),
        min(available),
        sum(all(min(first) <= x * x + m <= max(first) for x in range(-1, 3)) for m in Z),
        min(max(second) - 2 * t for t in range(3)),
        max(first),
        min(second),
    )


def test_quartic_thresholds_on_closed_intervals():
    # Minimize the original quadratic in t at its clamped vertex. A contact
    # with zero determines the exact threshold since its coefficient of p is positive.
    def threshold(start, end, scale, offset, constant):
        for j in range(-80, 81):
            p = Fraction(j, 8)
            linear = scale * p - offset
            t = min(end, max(start, -linear / 2))
            if t * t + linear * t + constant == 0:
                return p, t + Fraction(constant, t)
        raise AssertionError("missing contact")

    main, step = threshold(1, 4, 2, 17, 36)
    first, w1 = threshold(1, 9, 1, 12, 16)
    second, w2 = threshold(4, 9, 2, 15, 9)
    verify(-602, main, step, first, second, w1, w2)


def test_even_function_comparisons_including_zero_factors():
    # Strict order on the right half fixes all comparisons, so a representative suffices.
    def f(x):
        return -(x**2)

    xs = [x for x in Z if abs(x * x - 4) <= 6 and abs(x + 2) <= 6 and f(x * x - 4) >= f(x + 2)]
    first = [x for x in Z if (x * x - 9) ** 2 <= (x - 3) ** 2]
    second = [x for x in Z if f((x + 4) * (x - 1)) >= f(2 * x + 8)]
    verify(-603, sum(xs), min(xs), sum(first), len(second), max(first), max(second))


def test_piecewise_preimages_on_both_sides_of_zero():
    def branches(c, intercept, slope, square_on_left):
        def preimages(y):
            linear = (y - intercept) / slope
            roots = [linear] if (linear > 0 if square_on_left else linear < 0) else []
            if y + c >= 0:
                roots.append((-1 if square_on_left else 1) * sqrt(y + c))
            return roots

        outer = preimages(0)
        return outer, {x for t in outer for x in preimages(t)}

    def square_sum(xs):
        return sum(Fraction(x * x).limit_denominator(100) for x in xs)

    outer, roots = branches(1, 3, -2, True)
    v1, r1 = branches(4, 6, -1, True)
    v2, r2 = branches(4, -2, -1, False)
    verify(-604, square_sum(roots), max(outer), len(r1), square_sum(r2), min(v1), max(v2))


def test_two_reflections_on_whole_and_partial_periods():
    # Each root in the given piece is integral. Reflections preserve integrality.
    def fold(x, a, b):
        offset = (x - a) % (2 * (b - a))
        return b - abs(offset - (b - a))

    roots = [x for x in range(1, 2027) if (fold(x, 1, 5) - 2) ** 2 == 1]
    first = [x for x in range(124) if (fold(x, 0, 3) - 1) ** 2 == 1]
    second = [x for x in range(21) if (fold(x, -1, 2) + 1) ** 2 == 4]
    verify(
        -605,
        len(roots),
        sum(x < 9 for x in roots),
        len(first),
        sum(second),
        first[3] - first[0],
        second[1],
    )


def test_exponential_inequalities_by_exact_powers():
    xs = [m for m in range(-1, 11) if m != 3 and Fraction(m + 2, 5) ** (m * m - 7 * m) > 1]
    first = [k for k in range(10) if k != 3 and Fraction(k + 1, 4) ** (k * k - 7 * k + 6) <= 1]
    second = [
        m
        for m in range(1, 13)
        if m != 6 and Fraction(m, 6) ** (m * m - 11 * m) >= Fraction(m, 6) ** -18
    ]
    verify(
        -606,
        sum(xs),
        min(xs),
        sum(first),
        len(second),
        min(k for k in first if Fraction(k + 1, 4) > 1),
        max(m for m in second if m * m - 11 * m == -18),
    )


def test_variable_log_base_and_strict_boundaries():
    def values(base, slope, intercept, end):
        return {
            n: log((slope * n - intercept) / base**2, n / base)
            for n in range(1, end + 1)
            if n != base and slope * n > intercept
        }

    main = values(5, 11, 24, 30)
    first = values(6, 13, 36, 30)
    second = values(4, 9, 14, 10)
    xs = [n for n, y in main.items() if y > 2 or isclose(y, 2)]
    verify(
        -607,
        sum(xs),
        max(n for n in xs if n < 5),
        sum(y > 2 or isclose(y, 2) for y in first.values()),
        sum(n for n, y in second.items() if y < 2 and not isclose(y, 2)),
        max(n for n, y in first.items() if isclose(y, 2)),
        min(second),
    )


def real_roots(a, b, c):
    delta = b * b - 4 * a * c
    if delta < 0:
        return set()
    return {(-b + sign * sqrt(delta)) / (2 * a) for sign in (-1, 1)}


def test_absolute_exponential_inverse_multiplicity():
    def xs(base, coefficient, parameter, center=0):
        return {
            center + sign * log(root, base)
            for root in real_roots(1, -coefficient, parameter)
            if root >= 1
            for sign in (-1, 1)
        }

    # Above 25, all three quadratics have strictly negative discriminant.
    # An odd number of solutions requires the symmetry center x = 1 to be a root.
    third = Fraction(10 - 1, 2)
    assert len(xs(2, 10, 2 * third, 1)) == 3
    verify(
        -608,
        sum(m for m in Z if len(xs(2, 8, m)) == 4),
        len(xs(2, 8, 8 - 1)),
        sum(len(xs(3, 6, a)) == 4 for a in Z),
        third,
        next(a for a in Z if 0 in xs(3, 6, a)),
        max(real_roots(1, -10, 2 * third)),
    )


def test_moving_axis_by_direct_quadratic_roots():
    def candidates(lo, hi, slope, constant):
        # Half the sum of two interior roots must itself be interior.
        for m in range(lo + 1, hi):
            roots = real_roots(1, -2 * m, slope * m + constant)
            if len(roots) == 2 and all(lo < x < hi for x in roots):
                yield m

    verify(
        -609,
        sum(candidates(1, 12, 5, -4)),
        max(real_roots(1, -5, 4)),
        len(list(candidates(0, 9, 4, -3))),
        sum(candidates(2, 14, 7, -10)),
        Fraction(9**2 - 3, 2 * 9 - 4),
        max(real_roots(1, -7, 10)),
    )


def test_sum_to_product_overlapping_roots():
    # A grid of pi/60 contains both families of angles in all three cases.
    def roots(end, formula):
        return {Fraction(i, 60) for i in range(end) if abs(formula(i * pi / 60)) < 1e-10}

    main = roots(61, lambda x: sin(7 * x) + sin(x))
    common = roots(61, lambda x: sin(4 * x)) & roots(61, lambda x: cos(3 * x))
    assert len(common) == 1
    first = roots(120, lambda x: cos(5 * x) - cos(x))
    second = roots(31, lambda x: sin(8 * x) + sin(2 * x))
    shared = roots(120, lambda x: sin(3 * x)) & roots(120, lambda x: sin(2 * x))
    verify(
        -610,
        sum(main),
        sum(common),
        len(first),
        sum(second),
        len(shared),
        min(roots(31, lambda x: cos(3 * x))),
    )


def test_sine_plus_cosine_counting_both_endpoints():
    def count_angles(product, linear, constant, level):
        # Substitute sin(x)cos(x) = (t² - 1)/2 in the original expression.
        ts = real_roots(product / 2, linear, constant - product / 2 - level)
        return sum(1 if t == sqrt(2) else 2 for t in ts if 1 <= t <= sqrt(2))

    # Two distinct t values require a crossing on the shorter branch,
    # whose largest level is the value at x=0.
    ms = [m for m in range(244 - 240 + 1) if count_angles(200, -240, 244, m) == 4]
    t = Fraction(10, 8)
    first = 8 * (t * t - 1) / 2 - 10 * t + 6
    verify(
        -611,
        sum(ms),
        Fraction(max(real_roots(100, -240, 144 - 4))).limit_denominator(20),
        first,
        count_angles(98, -112, 113, 1),
        t,
        Fraction(max(real_roots(49, -112, 113 - 49 - 1))).limit_denominator(20),
    )


def test_monotonicity_by_sampling_between_possible_turning_points():
    # n <= 12 by the interval length. A turn occurs at a rational multiple
    # of pi with denominator at most 6*n. Check the sign at all subinterval
    # midpoints using a phase grid that also contains both endpoints.
    def valid(start, end, shift, sign):
        for n in range(1, 13):
            if all(sign(pi * ((i + 0.5) / 12 + shift)) > 0 for i in range(n * start, n * end)):
                yield n

    main = list(valid(2, 3, 1 / 6, cos))
    first = list(valid(3, 4, 0, sin))
    second = list(valid(4, 5, 0, cos))
    verify(
        -612,
        sum(main),
        min(n for n in main if (n + 1) / 6 >= 3 / 2),
        len(first),
        sum(second),
        1 / (Fraction(1, 3) - Fraction(1, 4)),
        Fraction(7, 2) / Fraction(1, 3),
    )


SOUND_LINES = {
    -601: "y²−4y＋3＝(y−2)²−1",
    -602: "t∈[1,4]时t+36/t的最小值=13",
    -603: "x≠−2时，|x+2|·|x−2|≤|x+2|⇔|x−2|≤1",
    -604: "f(1)=3−2×1=1",
    -605: "[1,9]内的根为1、3、7、9",
    -606: "−1≤m<3时f(x)单调递减",
    -607: "n=5时，1不可以作为对数的底数",
    -608: "t=2^|x|的取值范围为[1,+∞)",
    -609: "f(12)=144−24m＋5m−4=140−19m",
    -610: "恒有sin(7x)+sin x=2sin(4x)cos(3x)",
    -611: "sin x+cos x=1在[0,π/2]上有两个解",
    -612: "正弦函数的一个单调递增区间长度为π",
}


@pytest.mark.parametrize("qid", QUESTIONS)
def test_feedback_only_for_a_single_explicit_false_line(qid, monkeypatch):
    monkeypatch.setattr(evidence, "_MISTAKES", MISTAKES)
    drill = QUESTIONS[qid]
    topic = drill.topics.split()[0]
    question = {"source": "drill", "id": qid, "tags": [topic], "explanation": drill.explanation}
    grade = {"source": "ungraded", "verdict": "ungraded", "evidence": {}, "steps": []}
    bad = SAMPLES[qid]
    sound = SOUND_LINES[qid]
    result = evidence.refine(question, bad + "。\n答案：999", grade)
    assert result["verdict"] == "incorrect"
    assert result["feedback"] == MISTAKES[qid][1]
    assert result["evidence"] == {topic: 0.0}
    assert result["missed_step"]["source"] == "text"
    for work in (
        sound,
        drill.answer,
        "999",
        "答案：999",
        f"不能说{bad}",
        bad + "？",
        f"{bad}\n{sound}",
        f"{bad}，应改为{sound}",
        f"{sound}\n答案：999",
    ):
        assert evidence.refine(question, work, grade) is grade
    correct = {**grade, "source": "verified", "verdict": "correct", "evidence": {topic: 1.0}}
    conflict = evidence.refine(question, f"{bad}\n答案：{drill.answer}", correct)
    assert conflict["verdict"] == "ungraded" and not conflict["evidence"]
    assert "missed_step" not in conflict
    judged = {**grade, "source": "model"}
    assert evidence.refine(question, bad, judged) is judged
