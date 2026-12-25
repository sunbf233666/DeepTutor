"""Cross-check the hidden intermediate quantities for both compulsory volumes."""

from fractions import Fraction
from itertools import combinations, product
from math import acos, atan, cos, degrees, dist, hypot, isclose, pi, radians, sin, sqrt
import re
from statistics import pvariance

import pytest

from deeptutor.services.practice.tutor_coach import numeric_answer
from deeptutor.services.practice.tutor_repairs_core import REPAIRS
from deeptutor.services.practice.tutor_workings_core import WORKINGS

Z = range(-30, 31)


def piece(x, split, left, right):
    return left(x) if x < split else right(x)


def crossings(values, level):
    return sum((a - level) * (b - level) < 0 for a, b in zip(values, values[1:], strict=False))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def side_squared(a, b, angle):
    # Compute the displacement by endpoint coordinates instead of the cosine rule.
    return dist((a, 0), (b * cos(radians(angle)), b * sin(radians(angle)))) ** 2


def real_denominator(z):
    return (z * z.conjugate()).real


def prism_edges(n):
    # Base vertices 0,...,n-1 and corresponding top vertices n,...,2n-1.
    rings = [(offset + i, offset + (i + 1) % n) for offset in (0, n) for i in range(n)]
    return rings + [(i, i + n) for i in range(n)]


def prism_ratio(n):
    return Fraction(len(prism_edges(n)), n)


def non_skew_edges(n, edges):
    # AB is the edge between the first two base vertices. Compare directions
    # in a regular prism after excluding AB itself.
    def point(i):
        angle = 2 * pi * (i % n) / n
        return complex(cos(angle), sin(angle))

    count = 0
    for a, b in edges:
        if {a, b} == {0, 1}:
            continue
        incident = bool({a, b} & {0, 1})
        direction = (point(b) - point(a)) / (point(1) - point(0))
        parallel = a // n == b // n and isclose(direction.imag, 0, abs_tol=1e-10)
        count += incident or parallel
    return count


def parallel_faces(n, *, include_base):
    # Count normals parallel to the base normal of a right prism.
    normals = [(cos(2 * pi * i / n), sin(2 * pi * i / n), 0) for i in range(n)]
    normals.append((0, 0, 1))
    if include_base:
        normals.append((0, 0, -1))
    return sum(abs(dot(v, (0, 0, 1))) == 1 for v in normals)


def right_angle(v):
    return degrees(acos(dot(v, (0, 0, 1)) / hypot(*v)))


def three_faces(*edges):
    return sum(a * b for a, b in combinations(edges, 2))


def middle_sum(data):
    mid = len(data) // 2
    return sum(sorted(data)[mid - 1 : mid + 1])


def count_pairs(n, difference):
    return sum(abs(x - y) == difference for x, y in product(range(1, n + 1), repeat=2))


def expected_workings():
    return {
        # 集合与常用逻辑用语
        -201: (len({3, 7, 9, 12} & {1, 3, 9, 12}), len({4, 8, 15, 22} & {2, 8, 11, 22})),
        -202: (
            sum(x in {2, 3, 6, 9} for x in (1, 3, 4, 8)),
            sum(x in {1, 4, 5, 7, 10} for x in (2, 4, 6, 7, 9)),
        ),
        -203: (
            len(set(range(1, 10)) - {1, 2, 3, 5, 6, 8, 9}),
            len(set(range(10, 17)) - {10, 11, 12, 14, 16}),
        ),
        -204: (len(set(range(1, 6)) - {1}), len(set(range(1, 8)) - {1, 2})),
        -205: (sum(-3 < x <= 4 for x in Z), sum(-4 <= x < 5 for x in Z)),
        -206: (sum((23, 19)), sum((28, 25))),
        -207: (min(x for x in Z if x > 5 and x % 4 == 0), sum(x * x > 9 for x in range(-8, 9))),
        -208: (sum(m * m == 49 for m in Z), sum((k - 3) ** 2 == 16 for k in Z)),
        -209: (int(12 > 12), int(-4 <= -4)),
        # 一元二次函数、方程和不等式
        -210: (
            min(x for x in Z if (x + 5) * (x - 3) < 0),
            min(t for t in Z if (t - 7) * (t - 15) <= 0),
        ),
        -211: (((6 - 2 * 3) - (6 - 2 * 7)) / (7 - 3), (50 - 6 * 4) - (50 - 6 * 5)),
        # 函数的概念与性质
        -212: (next(x for x in Z if 3 * x - 2 == 13), next(t for t in Z if 10 - 2 * t == 2)),
        -213: (piece(1, 1, lambda x: 2 - x, lambda x: 4 * x + 3), 3 * 2),
        -214: (min((-5, 4)), max((62, 48, 56))),
        -215: (-(-6), next(y for y in Z if y == -y)),
        -216: (min(abs(x - 4) for x in range(-3, 2)), min(abs(t - 3) for t in range(5, 9))),
        -217: (crossings((6, 1, 3), 4), crossings((3, 8, 5), 6)),
        -218: (sum((-5, 2 * 3 + 5)), sum((13, 2 * 8 - 13))),
        -219: ((1 - 3) ** 2 + 1, (2 * 3 + 1) ** 2),
        -220: (7 + 7, -(-4)),
        -221: (min(Z, key=lambda x: x * x - 10 * x), min(Z, key=lambda x: 2 * x * x + 8 * x)),
        # 指数函数与对数函数
        -222: (round(64 ** (2 / 3)), round(81 ** (3 / 4))),
        -223: (Fraction(20 * 12, 15), Fraction(5 * 8, 400)),
        -224: (Fraction(1, 16), Fraction(1, 1) / Fraction(1, 8)),
        -225: (max(x for x in Z if 36 - x * x > 0), max(t for t in Z if t >= 0 and 30 - t * t > 0)),
        -226: (
            min(x for x in Z if abs(3 * x - 12) == 6),
            min(Fraction(k, 3) for k in Z if abs(k - 10) == 6),
        ),
        -227: (160 * Fraction(1, 2) ** 2, 320 * Fraction(3, 4) ** 2),
        # 三角函数
        -228: (cos(radians(60)), sin(radians(30))),
        -229: (1 - Fraction(7, 25) ** 2, 1 - Fraction(8, 17) ** 2),
        -230: (240 % 180, 225 % 180),
        -231: (cos(radians(85 - 25)), cos(radians(120))),
        -232: (1 + Fraction(-1, 3) ** 2, 1 + Fraction(2, 5) ** 2),
        -233: (sin(0.3) ** 2 + cos(0.3) ** 2, 2 * Fraction(1, 3)),
        -234: (sin(3 * pi / 2), sin(pi * 2 / 4)),
        -235: (degrees(2 * pi) / 180, 2 * pi / pi),
        -236: (
            max((Fraction(i, 6) for i in range(5)), key=lambda t: sin(3 * pi * t)),
            max(range(13), key=lambda t: 8 + 2 * sin(pi * t / 6)),
        ),
        -237: (hypot(8, 15), hypot(7, 24)),
        -238: (3 * (2 + 1) - 3 * 2, 4 * 2 - 4 * (2 - 1)),
        -239: (degrees(atan(sqrt(3) / 3)), degrees(atan(1))),
        # 平面向量及其应用
        -240: (sum([5] * 2), sum([2] * 3)),
        -241: (next(p for p in Z if p - 1 == 6), next(s for s in Z if 2 * s == 8)),
        -242: (-5 + 8, 8 - 9),
        -243: (4 * (-2), 6 * (-2)),
        -244: ((-2) * 10, 3 * 14),
        -245: (2 * 6, 4 * 5),
        -246: (dist((-2, 5), (6, -10)) ** 2, dist((5, 2), (-2, 26)) ** 2),
        -247: (dot((1, -7), (1, 1)), dot((4, 7), (2, 1))),
        -248: (sin(radians(30)), 12 * sqrt(2) / sin(radians(45))),
        -249: (side_squared(7, 15, 60), side_squared(6, 10, 120)),
        -250: (16 * sin(radians(150)), 4 * sqrt(2) * sin(radians(45))),
        -251: (cos(pi - acos(5 / 13)) + 5 / 13, cos(pi - acos(-4 / 9)) - 4 / 9),
        # 复数
        -252: (sum(z.imag < 0 for z in (-3j, -5j)), (-(1 - 5j)).imag),
        -253: (next(a for a in Z if a - 1 == 8), next(p for p in Z if p * 2 == -6)),
        -254: (real_denominator(1 - 2j), real_denominator(2 + 3j)),
        -255: ((3 - 9j).conjugate().imag, (-6 + 4j).conjugate().imag),
        -256: (((7 - 2j) - (2 + 10j)).imag, ((-4 + 6j) - (4 - 9j)).imag),
        # 立体几何初步
        -257: (
            sum(a // 8 == b // 8 for a, b in prism_edges(8)),
            prism_ratio(next(n for n in range(3, 34) if len(prism_edges(n)) == 33)),
        ),
        -258: (three_faces(9, 4, 2), three_faces(5, 3, 2)),
        -259: (9**2 * 4, 21 * 5),
        -260: (
            non_skew_edges(4, prism_edges(4)),
            non_skew_edges(3, [(0, 2), (1, 4), (3, 4), (4, 5)]),
        ),
        -261: (
            sum(min(edge) < 4 for edge in prism_edges(4)),
            sum(min(edge) < 5 for edge in prism_edges(5)),
        ),
        -262: (right_angle((1, 2, 0)), right_angle((3, -1, 0))),
        -263: (parallel_faces(6, include_base=False), parallel_faces(8, include_base=True)),
        -264: (hypot(4, 4, 7), hypot(9, 12, 20)),
        # 统计
        -265: (sum([78] * 20 + [88] * 30), sum([25] * 4 + [40] * 6)),
        -266: (middle_sum([3, 13, 8, 17, 4, 10]), middle_sum([90, 85, 101, 96, 94, 88, 92, 98])),
        -267: (pvariance([3, 3, 13, 13]), pvariance([-3, 5, 5, -3])),
        -268: (min(-7, 3, 8, -2, 9), min(-19, -6, -14, -10)),
        -269: ((10 - 6) * Fraction(6, 100), (45 - 40) * Fraction(36, 1000)),
        -270: (8 * Fraction(75, 100), 20 * Fraction(40, 100)),
        # 概率
        -271: (count_pairs(6, 2), count_pairs(5, 3)),
        -272: (160 - 153, 125 - 110),
        -273: (len(list(product("HT", repeat=2))), len(list(product(range(2), range(3))))),
        -274: (
            Fraction(2, 3) - Fraction(2, 3) * Fraction(3, 5),
            Fraction(3, 4) - Fraction(3, 4) * Fraction(5, 6),
        ),
        # 函数单调性进阶
        -275: (-min(x * x - 14 * x for x in Z), min(Z, key=lambda x: 2 * x * x - 16 * x + 1)),
        -276: (2**2 + 11, 2 * 3 + 1),
    }


EXPECTED = expected_workings()


def test_every_compulsory_transfer_has_a_distinct_intermediate_quantity():
    assert WORKINGS.keys() == REPAIRS.keys() == EXPECTED.keys()
    for qid, repair in REPAIRS.items():
        label, keys = WORKINGS[qid]
        labels = (label,) * len(keys) if isinstance(label, str) else label
        assert len(keys) == len(labels) == len(repair.variants) == 2, qid
        for caption, value, task in zip(labels, keys, repair.variants, strict=True):
            assert 2 <= len(caption.strip()) <= 80
            assert not re.search(r"(?:答案|结果|应填|等于|[=＝])\s*[-+−\d]", caption)
            assert numeric_answer(value) is not None, (qid, caption)
            assert numeric_answer(value) != numeric_answer(task.answer), (qid, caption)


@pytest.mark.parametrize(
    ("qid", "index", "expected"),
    [
        pytest.param(qid, index, value, id=f"{abs(qid)}-variant-{index + 1}")
        for qid, entries in EXPECTED.items()
        for index, value in enumerate(entries)
    ],
)
def test_compulsory_transfer_intermediate_value(qid, index, expected):
    result = numeric_answer(WORKINGS[qid][1][index])
    variant = REPAIRS[qid].variants[index]
    if isinstance(expected, float):
        assert isclose(result, expected, abs_tol=1e-10, rel_tol=1e-10), variant
    else:
        assert result == expected, variant
