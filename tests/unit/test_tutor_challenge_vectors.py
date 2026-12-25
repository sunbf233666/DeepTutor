"""Reconstruct the compulsory-volume challenges independently of the grading keys."""

from fractions import Fraction as F
from itertools import combinations, product
from math import isqrt
from statistics import mean, pvariance

import pytest

from deeptutor.services.practice import tutor_challenge_vectors as challenges
from deeptutor.services.practice import (
    tutor_coach,
    tutor_guides,
    tutor_method_drills,
    tutor_repairs,
    tutor_step_evidence,
)
from deeptutor.services.practice.tutor_guides_required_two import GUIDES

QUESTIONS = {q.id: q for q in challenges.DRILLS}


def test_each_method_has_one_original_blank_and_two_distinct_transfers():
    ids = set(range(-632, -620))
    assert len(challenges.DRILLS) == len(challenges.LINKS) == 12
    assert ids == set(QUESTIONS) == set(challenges.REPAIRS) == set(challenges.WORKINGS)
    assert ids == set(challenges.MISTAKES) == set(challenges.SAMPLES)
    assert len({q.title for q in QUESTIONS.values()}) == len(ids)
    prompts = set()
    linked = set()
    for topic, links in challenges.LINKS.items():
        for heading, qid in links.items():
            assert qid not in linked
            linked.add(qid)
            (guide,) = (g for g in GUIDES[topic] if g.title.partition(" · ")[0] == heading)
            assert [
                g["title"] for g in tutor_guides.public(topic) if g.get("question_id") == qid
            ] == [guide.title]
            q = QUESTIONS[qid]
            assert q.topics.split()[0] == topic
            assert not q.options and "$" not in q.text and q.explanation
            repair = challenges.REPAIRS[qid]
            labels, work = challenges.WORKINGS[qid]
            assert repair.method and repair.hint and repair.reteach
            assert len(repair.variants) == len(labels) == len(work) == 2
            assert all(labels)
            assert q.text not in prompts
            prompts.add(q.text)
            for task in (repair.step, *repair.variants):
                assert task.prompt not in prompts | {guide.problem, guide.check.prompt}
                prompts.add(task.prompt)
                assert task.why
            for task, key in zip(repair.variants, work, strict=True):
                assert F(task.answer) not in {F(key), F(q.answer)}
    assert linked == ids


SOUND_STEPS = {
    -621: "OC/OA=2/3",
    -622: "2a·b=40-9-25=6",
    -623: "cos C=(a²+b²-c²)/(2ab)=1/2",
    -624: "AB/AC=2/3",
    -625: "w=1-i-2i(z-(1-i))",
    -626: "(-2,3)关于y=0的对称点=(-2,-3)",
    -627: "OA²=4²+4²=32",
    -628: "切下部分体积/余下体积=1/4",
    -629: "组内方差加权平均=(4×5+6×乙组方差)/10",
    -630: "[10,25)组频率=25×0.026-10×0.020",
    -631: "两人都入选且三组齐全的选法数=2×5+1=11",
    -632: "两路概率之积=2/5×3/10=3/25",
}


@pytest.mark.parametrize("qid", QUESTIONS)
def test_wrong_line_identifies_only_the_authored_step(qid):
    q = QUESTIONS[qid]
    (item,) = (row for row in tutor_method_drills.method_drills() if row["id"] == qid)
    item["source"] = "drill"
    sample = challenges.SAMPLES[qid]
    grade = tutor_coach._verified(item, "0")
    result = tutor_step_evidence.refine(item, sample + "\n答案：0", grade)
    assert result["missed_step"] == {"topic": item["tags"][0], "quote": sample, "source": "text"}
    assert result["feedback"] == challenges.MISTAKES[qid][1]
    plan = tutor_repairs.plan_for(item, result)
    assert plan and plan["can_score"] and plan["quote"] == sample
    assert plan["step"]["answer"] == challenges.REPAIRS[qid].step.answer
    labels, keys = challenges.WORKINGS[qid]
    assert tuple(v["work_label"] for v in plan["variants"]) == labels
    assert tuple(v["work_answer"] for v in plan["variants"]) == keys
    for other in (
        SOUND_STEPS[qid],
        "不能写成" + sample,
        sample + "？",
        sample + "\n" + SOUND_STEPS[qid],
        sample + "+1",
        sample.replace("=", "≠", 1),
    ):
        assert tutor_step_evidence.refine(item, other + "\n答案：0", grade) == grade
    correct = tutor_coach._verified(item, q.answer)
    conflict = tutor_step_evidence.refine(item, sample + "\n答案：" + q.answer, correct)
    assert conflict["verdict"] == "ungraded" and conflict["evidence"] == {}


def _check(qid, answer, step, first, second):
    """Each transfer pair contains the working first and its final result second."""
    repair = challenges.REPAIRS[qid]
    actual = [
        QUESTIONS[qid].answer,
        repair.step.answer,
        *challenges.WORKINGS[qid][1],
        *(v.answer for v in repair.variants),
    ]
    expected = [answer, step, first[0], second[0], first[1], second[1]]
    assert actual == [str(F(value)) for value in expected], qid
    assert [tutor_coach.numeric_answer(key) for key in actual] == expected


def _crossing(c, d):
    # O=(0,0), A=(1,0), B=(0,1). Write P=A+t(D-A) and intersect with BC.
    t = (1 - c) / (1 - c * d)
    x, y = 1 - t, d * t
    assert 0 < x < c and 0 < y < d and x == (1 - y) * c
    return x, y, (1 - x) * (1 - y) - x * y


def _bounds(a2, b2, norm2, sign, u, v, center, radius):
    # Work in the a,b basis, with the direction vector u*a+v*b.
    ab = F(norm2 - a2 - b2, 2 * sign)
    assert ab * ab < a2 * b2
    along_a = u * a2 + v * ab
    along_b = u * ab + v * b2
    length2 = u * along_a + v * along_b
    length = isqrt(int(length2))
    assert length**2 == length2
    offset = center[0] * along_a + center[1] * along_b
    return ab, length, offset, offset - radius * length, offset + radius * length


def test_vector_coefficients_and_sharp_bounds():
    _, _, area = _crossing(F(2, 3), F(3, 4))
    x, y, small = _crossing(F(1, 3), F(2, 5))
    u, _, large = _crossing(F(3, 5), F(1, 2))
    _check(-621, 108 * area, 1 / F(2, 3), (x + y, 78 * small), (u, 24 / large))
    ab, _, _, _, maximum = _bounds(9, 25, 40, 1, 2, -1, (1, 0), 4)
    _, length, _, minimum, _ = _bounds(36, 16, 79, 1, 1, -1, (0, 1), 3)
    _, _, offset, _, upper = _bounds(9, 16, 14, -1, 1, 1, (-1, 0), 2)
    _check(-622, maximum, ab, (length, minimum), (offset, upper))


def _triangle(a, b, c2, area2, k):
    # Verify the proposed lengths meet both the given area and the side-angle identity.
    cos_c = F(a * a + b * b - c2, 2 * a * b)
    assert -1 < cos_c < 1 and 4 * area2 == (a * b) ** 2 * (1 - cos_c**2)
    assert a * a + b * b - c2 == k * a * b
    return cos_c


def _bisector(left, right, base, perimeter, squared):
    # Place B and C on the horizontal axis, project A, and measure AD directly.
    assert left + right + base == perimeter
    x = (left**2 - right**2 + base**2) / (2 * base)
    y2 = left**2 - x**2
    assert y2 > 0 and (x - base * left / (left + right)) ** 2 + y2 == squared
    return left + right, base


def test_triangle_conditions_and_bisector_foot():
    c = _triangle(4, 6, 28, 108, 1)
    v = _triangle(4, 5, 61, 75, -1)
    w = _triangle(5, 6, 25, 144, F(6, 5))
    _check(-623, 4 + 6, c, (v, (4 - 5) ** 2), (w, 5**2))
    s, a = _bisector(F(8), F(12), F(10), 30, 72)
    t, b = _bisector(F(5), F(10), F(9), 24, 32)
    u, d = _bisector(F(15, 2), F(10), F(21, 2), 28, 48)
    _check(-624, a, 8 * 12 / s**2, (t - b, 10 - 5), (u**2 - d**2, u))


def _length2(z):
    return F(z.real) ** 2 + F(z.imag) ** 2


def _rotation(z_at, center, factor, target, radius, accept, reference):
    # Rotate the two unit-spaced inputs geometrically, then intersect the image line with the circle.
    def image(t):
        return center + factor * (z_at(t) - center)

    v = image(0) - target
    d = image(1) - image(0)
    a, b, c = _length2(d), 2 * F((v * d.conjugate()).real), _length2(v) - radius**2
    root = isqrt(int(b * b - 4 * a * c))
    assert root**2 == b * b - 4 * a * c and root > 0
    choices = [(-b + root) / (2 * a), (-b - root) / (2 * a)]
    assert len({_length2(z_at(t) - reference) for t in choices}) == 2
    (t,) = (x for x in choices if accept(image(x)))
    assert _length2(image(t) - target) == radius**2
    return t, image(t), _length2(z_at(t) - reference)


def _mirror(axis, near, far, mark):
    # Coordinates are (along mirror, normal to mirror). Equal incidence/reflection slopes.
    h = near[1] - axis
    k = far[1] - axis
    assert h * k > 0
    p = F(k * near[0] + h * far[0], h + k)
    assert near[0] < p < far[0]
    return p, (p - mark) ** 2


def test_complex_plane_rotations_and_folds():
    _, w, a = _rotation(lambda t: t + 2j, 1 - 1j, -2j, 3 + 1j, 5, lambda z: z.imag > 0, 1)
    u, _, b = _rotation(lambda t: 2 + t * 1j, -1 + 1j, 1j, 2 + 1j, 5, lambda z: z.real > 0, -1j)
    v, _, c = _rotation(lambda t: t - 1j, 2 + 2j, 3j, 6 - 4j, 13, lambda z: z.imag < 0, 2 - 1j)
    _check(-625, a, w.real, (u, b), (v, c))
    _, squared = _mirror(1, (-2, 3), (10, 4), 3)
    _check(
        -626, squared, 2 * 1 - 3, _mirror(2, (-1, 4), (9, 5), -1), _mirror(-2, (0, 2), (14, 1), 5)
    )


def _sphere(side, height):
    # Radius from the circumcircle of an axial section, R=abc/(4S).
    radius = F(height**2 + side**2 / 2, 2 * height)
    x = height - radius
    assert x**2 + 2 * (side / 2) ** 2 == radius**2
    return x, radius


def _cut(d, e, left, right):
    # Use the unit coordinate tetrahedron with O at the origin. Recover the fraction
    # along OC from the lost volume as a fraction of the area of the cut base.
    small = F(left, left + right)
    f = (small / 6) * 3 / (d * e / 2)
    assert 0 < f < 1
    return small, f


def test_sphere_centres_and_directed_edge_ratios():
    x, r = _sphere(F(8), F(3 * 64, 8**2))
    y, s = _sphere(F(6), F(isqrt(45 - 3**2)))
    z, t = _sphere(F(10), F(isqrt(75 - 2 * 5**2)))
    assert x < 0 < y and z < 0
    _check(-627, r, x, (y, s**2), (z, 4 * t**2))
    small, f = _cut(F(2, 3), F(1, 2), 1, 4)
    _, g = _cut(F(3, 5), F(1, 4), 3, 37)
    _, h = _cut(F(1, 3), F(4, 5), 15, 85)
    _check(-628, f / (1 - f), small, (g, 18 * (1 - g)), (h, 32 * (2 * h - 1)))


def _observations(center, deviations):
    data = [F(center + d) for d in deviations]
    assert mean(data) == center
    return data


def _between(a, b):
    collapsed = [mean(a)] * len(a) + [mean(b)] * len(b)
    return pvariance(collapsed) * len(collapsed)


def _histogram(n, counts, sample, widths, heights):
    left, right, outside = counts
    assert sum(counts) == n
    assert F(left, n * widths[0]) == F(heights[0])
    assert F(left + right, n * sum(widths)) == F(heights[1])
    assert all(sample * count % n == 0 for count in counts)
    assert outside > 0
    return F(right, n), right * sample // n


def test_grouped_statistics_from_raw_observations_and_integer_populations():
    a = _observations(7, [-3, -1, 1, 3])
    b = _observations(12, [-5, -2, -1, 1, 2, 5])
    assert pvariance(a) == 5 and pvariance(a + b) == 14
    c = _observations(4, [-1, -1, 2])
    d = _observations(10, [-2, -2, -2, 2, 2, 2])
    assert pvariance(c) == 2 and pvariance(d) == 4
    e = _observations(3, [F(x, 2) for x in (-8, -1, 1, 3, 5)])
    f = _observations(11, [F(x, 2) for x in (-9, -3, 3, 4, 5)])
    assert pvariance(f) == 7 and pvariance(e + f) == 22
    _check(
        -629,
        pvariance(b),
        _between(a, b),
        (_between(c, d), pvariance(c + d)),
        (_between(e, f), pvariance(e)),
    )
    frequency, taken = _histogram(200, (40, 90, 70), 40, (10, 15), ("0.02", "0.026"))
    first = _histogram(150, (30, 54, 66), 50, (4, 6), ("0.05", "0.056"))
    other, count = _histogram(250, (50, 110, 90), 50, (5, 15), ("0.04", "0.032"))
    assert 110 - count == 88
    _check(-630, 90 - taken, frequency, first, (other, count / other))


def _teams(a, b, c):
    members = [(group, i) for group, size in enumerate((a, b, c)) for i in range(size)]
    all_groups = list(combinations(members, 4))
    counts = [0, 0, 0]
    for group in all_groups:
        if len({g for g, _ in group}) == 3:
            counts[len(set(group) & {(0, 0), (1, 0)})] += 1
    return len(all_groups), *counts


def _network(p, q, r, first, second, union, event):
    # Enumerate all eight physical configurations, without assuming route independence.
    states = {}
    for a, b, c in product((False, True), repeat=3):
        states[a, b, c] = (p if a else 1 - p) * (q if b else 1 - q) * (r if c else 1 - r)

    def prob(predicate):
        return sum(weight for state, weight in states.items() if predicate(*state))

    assert sum(states.values()) == 1
    assert prob(lambda a, b, c: a and b) == first
    assert prob(lambda a, b, c: a and c) == second
    assert prob(lambda a, b, c: a and (b or c)) == union
    return prob(lambda a, b, c: a and b and c), prob(event)


def test_probability_by_exhaustive_enumeration():
    n, _, exactly, both = _teams(4, 3, 2)
    m, no, one, two = _teams(5, 3, 2)
    k, none, only, excluded = _teams(3, 4, 5)
    _check(-631, F(exactly, n), both, (no, F(one + two, m)), (excluded, F(none + only, k)))
    joint, goal = _network(
        F(4, 5), F(1, 2), F(3, 8), F(2, 5), F(3, 10), F(11, 20), lambda a, b, c: b and c
    )
    _, v = _network(
        F(2, 3), F(1, 2), F(3, 4), F(1, 3), F(1, 2), F(7, 12), lambda a, b, c: b and not c
    )
    _, w = _network(F(3, 5), F(2, 3), F(3, 4), F(2, 5), F(9, 20), F(11, 20), lambda a, b, c: b == c)
    _check(-632, goal, joint, (F(2, 3), v), (F(3, 5), w))
