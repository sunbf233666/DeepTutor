"""Recompute every new volume-two self-check independently of the answer key."""

from cmath import phase
from collections import Counter
from fractions import Fraction
from itertools import combinations, permutations, product
from math import acos, degrees, isqrt, prod
from statistics import mean, median, pvariance

from deeptutor.services.practice.exam_schema import CURRICULUM
from deeptutor.services.practice.tutor_coach import numeric_answer
from deeptutor.services.practice.tutor_guides_core import GUIDES as BASE
from deeptutor.services.practice.tutor_guides_required_two import GUIDES


def test_every_required_two_topic_adds_distinct_worked_examples():
    topics = [
        topic for book, _, _, names in CURRICULUM if book == "必修第二册" for topic in names.split()
    ]
    assert list(GUIDES) == topics and len(topics) == 35
    assert sum(map(len, GUIDES.values())) == 84
    aliases = Counter(alias for group in GUIDES.values() for g in group for alias in g.aliases)
    assert max(aliases.values()) == 1
    for topic, methods in GUIDES.items():
        combined = BASE[topic] + methods
        assert len(methods) >= 2 and len(combined) >= 3
        assert len({g.title.partition(" · ")[0] for g in combined}) == len(combined)
        assert len({g.problem for g in combined}) == len(combined)
        assert len({g.check.prompt for g in combined}) == len(combined)
        for g in methods:
            assert len(g.aliases) >= 2 and any(len(s) >= 3 for s in g.aliases)
            assert len(g.formulas) >= 2 and len(g.steps) >= 3
            assert g.problem != g.check.prompt
            for field in (g.cue, *g.formulas, g.problem, *g.steps, g.trap, *g.check):
                assert field.strip() and field.count("$") % 2 == 0, g.title
                assert not any(ord(c) < 32 for c in field), g.title


def _compare_chapter(chapter, expected):
    topics = next(
        names.split()
        for book, number, _, names in CURRICULUM
        if book == "必修第二册" and number == chapter
    )
    assert list(expected) == topics
    for topic in topics:
        for guide, answer in zip(GUIDES[topic], expected[topic], strict=True):
            assert numeric_answer(guide.check.answer) == answer, (topic, guide.title)


def _root(square):
    root = isqrt(square)
    assert root * root == square
    return root


def test_vectors_and_triangles():
    # Solve the two change-of-basis equations directly, without using the key.
    x, y = next(
        (x, y) for x, y in product(range(-5, 6), repeat=2) if (x + 3 * y, 2 * x - y) == (5, 3)
    )
    t = next(t for t in range(16) if (4 * t, 1) == (15 + t, -4 + t))
    # The angle-bisector direction is the sum of the two unit directions.
    bisector = (Fraction(4, 5), 1 + Fraction(3, 5))
    # A = (1, 1), H = (1+2s, 1+s), PH perpendicular to (2, 1).
    s = Fraction(2 * (0 - 1) + (6 - 1), 2 * 2 + 1)
    # Triangle with b+c=13, opposite side 7, included angle 60 degrees.
    b, c = next(
        (b, c)
        for b, c in combinations(range(1, 13), 2)
        if b + c == 13 and b * b + c * c - b * c == 7**2
    )
    # Compute the angle bisector using the cosine rule in ABD.
    bd = Fraction(6 * 5, 5 + 7)
    cosine_b = Fraction(5**2 + 6**2 - 7**2, 2 * 5 * 6)
    tangent_a, tangent_b = Fraction(1, 2), Fraction(1, 3)
    _compare_chapter(
        6,
        {
            "向量线性运算": (Fraction(-3 - 7, 2), _root(9**2 + 12**2) // 3),
            "平面向量基本定理": (x - y, Fraction(5 - 2, 2 + 5 + 3)),
            "向量坐标运算": (4 * t, 4 + (6 - 2)),
            "向量数量积": (
                Fraction(8**2 - 4**2, 4 * 3),
                (-3) * 3 + (-6) ** 2,
                7 - 2 * _root(5**2 + 12**2),
            ),
            "向量垂直": (Fraction(3, 2) ** 2, Fraction(2 * (8 - 2), 3)),
            "向量夹角": (
                sum(k - 2 < 0 and -2 - k != 0 for k in range(-4, 5)),
                3 * bisector[1] / bisector[0],
            ),
            "向量的模": (
                _root(min((7 - 3 * u) ** 2 + 3**2 for u in (0, 1))),
                Fraction(2 + 2 * Fraction(1, 2), 2 - 2 * Fraction(1, 2)),
            ),
            "向量投影": (1 + 2 * s, -5 * Fraction(3, 5) + 10 * Fraction(4, 5)),
            "正弦定理": (
                # Taking the two adjacent sides both equal to 1 gives c² = 3.
                round(degrees(acos((2 - 3) / 2))),
                Fraction(80**2, 2),
            ),
            "余弦定理": (
                2 * (7**2 + 9**2) - 4 * 5**2,
                abs(b - c),
                5**2 + bd**2 - 2 * 5 * bd * cosine_b,
            ),
            "三角形面积": (
                # Shoelace sum for A(2,1), B(-1,3), C(4,5).
                Fraction(abs(2 * (3 - 5) - (5 - 1) + 4 * (1 - 3)), 2),
                7 / (Fraction(1, 4) * Fraction(2, 3)) - 7,
            ),
            "三角形内角关系": (
                -(tangent_a + tangent_b) / (1 - tangent_a * tangent_b),
                (180 - 76) // 2,
            ),
        },
    )


def test_complex_numbers():
    # Compute with complex arithmetic, not the symbolic formula in the guide.
    root = next(
        complex(x, y)
        for x, y in product(range(1, 10), range(-9, 10))
        if complex(x, y) ** 2 == -7 + 24j
    )
    negative = next(
        z.imag
        for x, y in product(range(-10, 11), range(-10, 0))
        if (z := complex(x, y)) ** 2 + 6 * z + 25 == 0
    )
    c = 1 + 1j
    z = (1 + 3**0.5 * 1j) / 2
    pure_imaginary = next(
        m for n in range(-15, 16) if (m := Fraction(n, 3)) * 3 == 2 and (m - 2j) / (3 + 1j) != 0
    )
    equal_distances = next(x for x in range(-6, 7) if abs(x + 1j - 4) == abs(x + 3j))
    _compare_chapter(
        7,
        {
            "复数的概念": (
                sum(m + 3 > 0 and m - 2 < 0 for m in range(-5, 6)),
                degrees(phase(-2 - 2j)) % 360,
            ),
            "复数相等": (root.imag, negative),
            "复数四则运算": (
                (sum(prod([1j] * k) for k in range(7, 103)) + prod([1j] * 104)).real,
                (c - 1j * (3 - 2j - c)).real,
                ((1 - 1j) ** 8).real,
            ),
            "共轭复数": (round((z**3 + z ** (-3)).real), pure_imaginary),
            "复数的模": (
                equal_distances,
                _root(6**2 + (7 + 1) ** 2),
                Fraction(int(abs((1 - 1j) ** 4 * (5 + 12j))), int(abs(3 + 4j))),
            ),
        },
    )


def test_solids():
    edges = list(combinations("ABCD", 2))
    disjoint = sum(not set(first) & set(second) for first, second in combinations(edges, 2))
    # For the square pyramid the base has circumradius 4, the apex is at height 8.
    center = next(x for x in range(-10, 11) if (8 - x) ** 2 == x * x + 4**2)
    _compare_chapter(
        8,
        {
            "空间几何体": (_root(13**2 - ((16 - 6) // 2) ** 2), 5 * 4),
            "几何体表面积": (
                8**2 + 4 * 8 * _root(3**2 + 4**2) // 2,
                6 * 5**2 - 3**2 + 5 * 3**2,
            ),
            "几何体体积": (
                250 - 250 * Fraction(9, 25) * Fraction(3, 5),
                144 * Fraction(1, 2) ** 2 * Fraction(1, 3),
                6**3 - 4 * (6 * 6 // 2) * 6 // 3,
            ),
            "空间直线位置关系": (disjoint, 2 * (36 // 4)),
            "线面平行": (_root(10**2 - 6**2), _root(5**2 + 12**2) * 4),
            "线面垂直": (_root(10**2 - 6**2), _root(8**2 + 15**2)),
            "面面垂直": (
                _root(2**2 + 6**2 + 9**2),
                9 * _root(13**2 - 5**2) // 3,
            ),
            "球与多面体": (
                8 - center,
                Fraction(48 * 3, 96),
                _root(6**2 + 8**2 + 24**2),
            ),
        },
    )


def _percentile(sample, p):
    ordered = sorted(sample)
    index, remainder = divmod(len(ordered) * p, 100)
    if remainder:
        return ordered[index]
    return Fraction(ordered[index - 1] + ordered[index], 2)


def test_statistics():
    scores = [60] * 4 + [70] * 6 + [80] * 9 + [90]
    distances = [sum(abs(x - k) for k in [2, 5, 9, 20]) for x in range(0, 22)]
    spans = [2, 9, 10, 11, 15, 15]
    options = [11, 4, 6, 13, 9, 8, 1]
    lower, upper = (_percentile([*range(1, 10), 18], p) for p in (25, 75))
    ties = [9] * 5 + [10] * 10 + [11] * 10
    frequencies = (Fraction(12, 100), Fraction(30, 100), Fraction(58, 100))
    _compare_chapter(
        9,
        {
            "平均数": (
                6 * 502 - sum([499, 505, 501, 498, 503]),
                Fraction(2 * 90, (90 // 30) + (90 // 45)),
            ),
            "中位数": (median(scores), distances.count(min(distances))),
            "方差与标准差": (
                # A direct sample satisfying both original conditions.
                pvariance([9, 15] * 4),
                pvariance([2, 4, 6, 4]),
                pvariance([Fraction(1)] * 15 + [Fraction(0)] * 35),
            ),
            "极差": (
                min(max(group) - min(group) for group in combinations(spans, 5)),
                min(max(group) - min(group) for group in combinations(options, 4)),
            ),
            "频率分布直方图": (
                mean([Fraction(4, 100)] * 10 + [Fraction(1, 100)] * 20),
                mean([max(range(5))] * 2 + [max(range(5, 10))] * 3),
                next(
                    n for n in range(1, 101) if all((p * n).denominator == 1 for p in frequencies)
                ),
            ),
            "百分位数": (
                max(p for p in range(1, 100) if _percentile(range(1, 11), p) == 8),
                upper + Fraction(3, 2) * (upper - lower),
                sum(_percentile(ties, p) == 10 for p in range(1, 100)),
            ),
        },
    )


def test_probability():
    cards = list(product(range(1, 9), repeat=2))
    groups = list(combinations(range(8), 3))
    orders = list(permutations(range(8)))
    a, b, c = {1, 2}, {1, 3}, {2, 3}
    # Enumerate microstates for independent A, B, C with probabilities 4/5, 1/2, 2/3.
    systems = list(product(range(5), range(2), range(3)))
    _compare_chapter(
        10,
        {
            "古典概型": (
                Fraction(sum(x < y for x, y in cards), len(cards)),
                Fraction(sum(sum(i < 3 for i in group) == 1 for group in groups), len(groups)),
                Fraction(sum(row.index(0) + 1 == row.index(1) for row in orders), len(orders)),
            ),
            "频率估计概率": (
                Fraction(60 * 90, 15),
                30 * 16 * Fraction(350, 800),
                next(n for n in range(20) if Fraction(10 + n, 17 + n) >= Fraction(7, 10)),
            ),
            "样本空间": (
                sum(x + y in (5, 10) for x, y in product(range(1, 7), repeat=2)),
                2 * (60 - 8) - 35 - 27,
                Fraction(1, 2) * Fraction(1, 5),
            ),
            "事件的独立性": (
                next(
                    q
                    for q in (Fraction(i, 12) for i in range(13))
                    if Fraction(2, 3) + q - Fraction(2, 3) * q == Fraction(11, 12)
                ),
                Fraction(sum(x < 4 and (y == 0 or z < 2) for x, y, z in systems), len(systems)),
                Fraction(len(a & b & c), 4) - Fraction(len(a) * len(b) * len(c), 4**3),
                next(
                    k
                    for k in range(1, 10)
                    if Fraction(sum(0 in trial for trial in product(range(3), repeat=k)), 3**k)
                    >= Fraction(4, 5)
                ),
            ),
        },
    )
