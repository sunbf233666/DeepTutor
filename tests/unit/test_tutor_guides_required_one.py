"""Check the volume-one extensions against the syllabus and independent calculations."""

from fractions import Fraction
from itertools import combinations, product
from math import (
    acos,
    asin,
    atan,
    atan2,
    cos,
    hypot,
    isclose,
    log,
    pi,
    prod,
    radians,
    sin,
    sqrt,
    tan,
)

import pytest

from deeptutor.services.practice.exam_schema import CURRICULUM
from deeptutor.services.practice.tutor_coach import numeric_answer
from deeptutor.services.practice.tutor_guides_core import GUIDES as CORE
from deeptutor.services.practice.tutor_guides_required_one import GUIDES

Z = range(-60, 61)


def test_volume_one_coverage_and_independence():
    topics = [
        topic
        for volume, _, _, names in CURRICULUM
        if volume == "必修第一册"
        for topic in names.split()
    ]
    assert len(topics) == 39
    assert list(GUIDES) == topics
    names = {
        alias
        for entries in CORE.values()
        for method in entries
        for alias in (method.title, *method.aliases)
    }
    prompts = {method.check.prompt for entries in CORE.values() for method in entries}
    problems = {method.problem for entries in CORE.values() for method in entries}
    for topic, entries in GUIDES.items():
        assert len(entries) >= 2 and len(entries + CORE[topic]) >= 3, topic
        for method in entries:
            assert len(method.steps) >= 3 and len(method.formulas) >= 2, method.title
            assert method.problem not in problems and method.check.prompt not in prompts
            assert len(method.aliases) >= 2 and method.problem != method.check.prompt
            prompts.add(method.check.prompt)
            problems.add(method.problem)
            for key in (method.title, *method.aliases):
                assert key not in names and len(key) >= 3, key
                names.add(key)
            for content in (
                method.cue,
                *method.formulas,
                method.problem,
                *method.steps,
                method.trap,
                *method.check,
            ):
                assert content.strip() and content.count("$") % 2 == 0, method.title


def count_exactly_two(pairs, shared):
    # Count individual registrations for a concrete realization of the three overlaps.
    common = set(range(shared))
    groups = [common.copy() for _ in pairs]
    offset = shared
    for size, (left, right) in zip(pairs, combinations(groups, 2), strict=True):
        add = set(range(offset, offset + size - shared))
        left.update(add)
        right.update(add)
        offset += len(add)
    return sum(sum(x in group for group in groups) == 2 for x in range(offset))


def interpolate(points, x):
    """Lagrange interpolation avoids assuming the polynomial's factored form."""
    return sum(y * prod(Fraction(x - b, a - b) for b, _ in points if b != a) for a, y in points)


def quadratic_limit():
    # The endpoint fixes the least coefficient. Check the second root is beyond [1, 3].
    m = Fraction(10 * 3 - 3**2 - 16, 3)
    assert 10 - m - 3 > 3
    return m


def piece(x):
    return 3 - x if x < 1 else 2 * x - 4


def reciprocal_limit():
    # At the boundary, x+k/x has its minimum at x=6 by equality in AM-GM.
    # If the minimum moves to the left of 6 the last part is increasing.
    return next(k for k in range(1, 100) if sqrt(k) >= 6)


def odd_parameters():
    candidates = []
    for a, b in product(range(-8, 9), repeat=2):
        domain = set(range(b - 6, 2 * b + 1))
        if len(domain) < 2 or {-x for x in domain} != domain:
            continue
        values = {x: x**3 + (a - 5) * x * x + 2 * x for x in domain}
        if all(values[x] == -values[-x] for x in domain):
            candidates.append(a + b)
    (answer,) = candidates
    return answer


def mirror_value(x):
    # Reflect successively. Never assume a specific period.
    while x not in (1, 2):
        assert x > 3 or x < -2
        x = 6 - x if x > 3 else -4 - x
    return {1: 4, 2: -3}[x]


def factor_weight(n):
    total = 0
    for prime, weight in ((2, 4), (5, 3)):
        while n % prime == 0:
            n //= prime
            total += weight
    assert n == 1
    return total


def constant_value(values):
    first, *rest = values
    assert rest
    assert all(isclose(v, first, rel_tol=1e-10, abs_tol=1e-10) for v in rest)
    return first


def log_factor_sum():
    # Recover the exponents by testing exact rational products, without rounding logs.
    (answer,) = (
        p + q + r
        for p, q, r in product(range(-4, 5), repeat=3)
        if Fraction(2) ** p * Fraction(3) ** q * Fraction(10) ** r == Fraction(72, 1000)
    )
    return answer


def spread(values):
    return max(values) - min(values)


def real_squares(k):
    return {sqrt(k), -sqrt(k)} if k >= 0 else set()


def rotated_coordinate_sum():
    rotated = complex(3, 5) * 1j
    return rotated.real + rotated.imag


def trig_ratio(x):
    return (sin(x) - 3 * cos(x)) / (2 * sin(x) + cos(x))


def sind(x):
    return sin(radians(x))


def cosd(x):
    return cos(radians(x))


def smallest_shift(f, subdivisions):
    sample = [f(x * pi / subdivisions) for x in range(2 * subdivisions)]
    return next(
        Fraction(k, subdivisions)
        for k in range(1, len(sample) + 1)
        if all(
            isclose(u, v, abs_tol=1e-10)
            for u, v in zip(sample, sample[k:] + sample[:k], strict=True)
        )
    )


def decreasing(f, left, right):
    values = [f(left + (right - left) * k / 100) for k in range(101)]
    return all(u > v for u, v in zip(values, values[1:], strict=False))


def increasing_runs(values):
    rising = [u < v for u, v in zip(values, values[1:], strict=False)]
    return sum(positive and (i == 0 or not rising[i - 1]) for i, positive in enumerate(rising))


def mixed_minimum():
    # Differentiate the original expression: 2(cos x-sin x)(2(cos x+sin x)+1).
    angle = asin(-1 / (2 * sqrt(2)))
    stationary = (pi / 4, 5 * pi / 4, angle - pi / 4, 3 * pi / 4 - angle)
    return min(4 * sin(x) * cos(x) + 2 * sin(x) + 2 * cos(x) for x in stationary)


def first_alignment():
    return next(
        Fraction(k, 6)
        for k in range(1, 7)
        if all(
            isclose(cos(2 * (x - k * pi / 6)), cos(2 * x + pi / 3), abs_tol=1e-10)
            for x in (0, pi / 4, pi / 3)
        )
    )


def expected_checks():
    # Exact arithmetic for the rational examples, with radian evaluation as an
    # independent route for trigonometry. The keys also detect missing exercises.
    return {
        "交集": (
            sum(t for t in Z if len(set(range(1, 8)) & set(range(t - 2, t + 1))) == 1),
            sum(x for x in range(-35, 46) if x % 4 == x % 6 == 0),
        ),
        "并集": (
            max(t for t in Z if all(x < 5 or x >= 2 * t - 3 for x in Z)),
            sum({1, 2, 3, 4} | set(b) == set(range(1, 7)) for b in combinations(range(1, 7), 4)),
        ),
        "补集": (
            sum((x % 3 == 0) != (x > 7) for x in range(1, 13)),
            sum(x for x in range(-3, 9) if not (-2 <= x < 1 or 4 <= x <= 7)),
        ),
        "集合的包含关系": (
            sum(set(range(a, a + 4)) <= set(range(-2, 6)) for a in Z),
            sum(n * n % 3 == 0 and n % 6 != 0 for n in range(1, 31)),
        ),
        "集合的表示": (
            sum({0, x + y, x * y} == {0, 4, 5} for x, y in product(range(6), repeat=2)),
            sum(x for x in range(-15, 21) if (x - 13) % 5 == 0),
        ),
        "集合元素计数": (
            count_exactly_two((9, 11, 7), 4),
            sum(max(s) - min(s) == 3 for s in combinations(range(1, 9), 3)),
        ),
        "充分条件与必要条件": (
            sum(x % 6 == 0 and x % 4 != 0 for x in range(1, 37)),
            sum(n * n % 12 == 0 for n in range(1, 61)),
        ),
        "全称量词与存在量词": (
            sum(all(abs(x - y) <= 4 for x in (2, 5, 8)) for y in Z),
            sum(any(m < 3 * n < m + 3 for n in Z) for m in range(13)),
        ),
        "命题的否定": (
            sum(x * x >= 9 and x <= 3 for x in range(-6, 8)),
            min(n for n in range(11) if not (10 - n >= 7 and n <= 1)),
        ),
        "一元二次不等式": (
            sum(a for a in Z if sum((x - a) * (x - 6) < 0 for x in Z) == 3),
            interpolate(((0, 15), (1, 0), (5, 0)), 3),
            quadratic_limit(),
            sum(sum((x + 1) ** 2 <= a for x in Z) == 5 for a in Z),
        ),
        "不等式的性质": (
            max((u + v) / 2 - 3 * (u - v) / 2 for u in (2, 5) for v in (1, 4)),
            sum(2 * x + 8 >= 0 and sqrt(2 * x + 8) > x for x in Z),
        ),
        "函数值": (
            next(u for u, v in product(Z, repeat=2) if 3 * u - v == 12 and 3 * v - u == -4),
            1 + sum(n * n for n in range(2, 11, 3)),
        ),
        "分段函数": (
            sum(piece(piece(x)) for x in (0, 2)),
            len({x + 2 if x < 0 else 5 - x for x in range(-3, 5)}),
            max(min(3 * x + 2, 14 - x) for x in Z),
        ),
        "函数单调性": (
            sum(-2 <= x - 1 <= 7 and -2 <= 5 - x <= 7 and (x - 1) ** 3 < (5 - x) ** 3 for x in Z),
            max(x for x in Z if (x + 1) ** 2 <= (7 - x) ** 2),
            reciprocal_limit(),
        ),
        "函数奇偶性": (
            odd_parameters(),
            -(2 * (-4) ** 2 + (-4) - 3),
            (Fraction(3) ** 2 + 2 * 2**2 - Fraction(3) ** -2 - 2 * (-2) ** 2) / 2,
        ),
        "函数最值": (
            max(Fraction(6 * x, x * x + 9) for x in Z),
            min(hypot(i / 5, 3) + hypot(i / 5 - 12, 2) for i in range(61)),
            min(9 - (i / 10 + 1) ** 2 for i in range(-40, 20)),
        ),
        "函数图象": (
            next(x for x in Z if 2 * x - 1 == 7) + 4 * (-3) + 5,
            sum(x for x in Z if x != 3 and (x - 3) * (x * x - 1) / (x - 3) == 8),
            interpolate(((5, 12), (11, 3)), 9),
        ),
        "函数对称性": (
            next(a for a in Z if all(2 * a - (5 - 2 * t) == 2 * t - 11 for t in Z)),
            mirror_value(101) + mirror_value(204),
            sum((x - 2) ** 3 - 3 for x in range(-2, 7)),
        ),
        "复合函数": (
            min((abs(x - 1) - 4) ** 2 for x in range(-1, 4)),
            sum(x for x in Z if ((x + 2) ** 2 - 1) * ((x + 2) ** 2 - 9) == 0),
        ),
        "抽象函数": (
            next(Fraction(1, x) for x in range(1, 100) if x * x == 81),
            sum(5 * x * x < 5 * x + 5 * 6 for x in Z),
            factor_weight(25) - factor_weight(8),
        ),
        "二次函数": (
            interpolate(((0, 3), (2, -5), (4, 3)), 5),
            min(max((x + 1) ** 2 - 2 for x in range(t, t + 7)) for t in Z),
            sum(k < 9 and 0 < 3 - sqrt(9 - k) and 3 + sqrt(9 - k) < 5 for k in Z),
        ),
        "指数运算": (
            9 ** (log(2, 3) - log(7, 3) / 2) * 7,
            sum(((3 + sign * sqrt(5)) / 2) ** 4 for sign in (-1, 1)),
            constant_value((abs(x + 4) + abs(x - 2) for x in range(-3, 2))),
        ),
        "对数运算": (
            log_factor_sum(),
            sum(
                Fraction(3) ** n
                for n in range(-10, 11)
                if isclose(log(3**n, 3) ** 2 - 2 * log(3**n, 3), 3)
            ),
            spread([x for x in range(2, 100) if isclose(log(x, 9) + log(9, x), 2.5)]),
        ),
        "指数函数": (
            sqrt(12 * 192),
            next(
                Fraction(2) ** (-x) + 3 + x
                for x in Z
                if Fraction(2) ** (-x) == Fraction(2) ** (x + 2 - x)
            ),
            sum(a + 3 != 1 and (a + 3) ** (a - 2) < 1 for a in range(-2, 7)),
        ),
        "对数函数": (
            next(Fraction(1, n) for n in range(2, 10) if isclose(log(9, 1 / n), -2)),
            next(x for x in range(5, 100) if isclose(2 * log(x - 4, 3) + 1, 5)),
            sum(log(15 - n, n) > 1 for n in range(2, 15)),
            sum(1 < log(y, b) < 2 for b, y in ((2, 5), (1 / 3, 1 / 5), (4, 2), (3, 8))),
        ),
        "函数零点": (
            sum(k for k in Z if len({-3} | real_squares(k)) == 2),
            sum(m * m > 36 and m > 0 for m in range(-30, 12)),
            sum(k > 0 and 36 - 4 * k > 0 for k in Z),
            sum(sum(v - 3 < 0 for v in real_squares(m)) + (m >= 4) == 3 for m in Z),
        ),
        "函数模型": (
            next(x for x in Z if x >= 0 and 9 + 3 * max(0, x - 2) == 27),
            next(k for k in range(1, 100) if isclose(5 * log(k, 2) + 12, 32)),
            max((p - 4) * (44 - 2 * p) for p in range(5, 17)),
        ),
        "特殊角三角函数值": (
            sum(x for x in range(360) if isclose(sin(radians(x)), -sqrt(3) / 2)),
            rotated_coordinate_sum(),
        ),
        "同角三角函数关系": (
            prod(((sqrt(17) + 1) / 6, (sqrt(17) - 1) / 6)),
            trig_ratio(atan(2)),
            sin(atan2(15, -8)) + cos(atan2(15, -8)),
        ),
        "诱导公式": (
            sind(23) ** 2 + sind(67) ** 2 + 2 * cosd(113) / sind(23),
            constant_value(
                2 * cos((n + 1) * pi + pi / 3) for n in range(-8, 9) if sin(n * pi + pi / 6) > 0
            ),
            constant_value(sum(sin(x + k * pi / 2) ** 2 for k in range(4)) for x in (0, 0.37, 1.2)),
        ),
        "两角和与差公式": (
            cos(acos(3 / 5) + acos(5 / 13)),
            tan(atan(2) - atan(-1 / 4)),
            8 * sind(15) * sind(75),
        ),
        "二倍角公式": (
            sin(acos(7 / 25) / 2),
            prod(cos(k * pi / 7) for k in (1, 2, 4)),
            tan((atan(-3 / 4) + pi) / 2),
        ),
        "三角恒等变换": (
            ((sind(75) + sind(15)) / (cosd(15) - cosd(75))) ** 2,
            2 * cosd(75) * cosd(15) + 2 * sind(75) * sind(15),
            constant_value(0.6 / (1 - c) + 0.6 / (1 + c) for c in (-0.8, 0.8)),
        ),
        "三角函数图象": (
            min(
                (Fraction(k, 6) for k in range(1, 6)), key=lambda x: sin(3 * float(x) * pi - pi / 2)
            ),
            min(
                (
                    Fraction(k, 12)
                    for k in range(-12, 13)
                    if isclose(abs(sin(2 * k * pi / 12 + pi / 6)), 1)
                ),
                key=abs,
            ),
            sum(isclose(cos(k * pi / 3), -0.5) for k in range(16)),
        ),
        "三角函数周期": (
            smallest_shift(lambda x: abs(sin(3 * x)) + abs(cos(3 * x)), 24),
            next(
                Fraction(k, 2)
                for k in range(1, 24)
                if isclose(cos(pi / 2 + pi * k / 7), 0, abs_tol=1e-10)
            ),
            smallest_shift(lambda x: cos(6 * x) + cos(9 * x), 36),
        ),
        "三角函数单调性": (
            max(
                Fraction(k, 2)
                for k in range(1, 21)
                if decreasing(lambda x: cos(k * x / 2 + pi / 4), 0, pi / 6)
            ),
            sum(y > sind(50) for y in (cosd(42), sind(53), sind(129), cosd(135), sind(162))),
            increasing_runs([cos(2 * k * pi / 16) ** 2 for k in range(33)]),
        ),
        "三角函数最值": (
            min(3 * cos(k * pi / 16) ** 2 + 12 * cos(k * pi / 16) + 1 for k in range(33)),
            mixed_minimum(),
            max(3 * sin(x) / (5 + 4 * cos(x)) for x in (0, pi, acos(-4 / 5), -acos(-4 / 5))),
        ),
        "图象平移": (
            cos(pi / 6 * 3 - pi / 2),
            first_alignment(),
            min(
                Fraction(k, 18)
                for k in range(1, 19)
                if isclose(sin(3 * k * pi / 18 + pi / 6), 0, abs_tol=1e-10)
            ),
        ),
        "正切函数": (
            sum(k != 90 and tan(radians(k)) >= 1 - 1e-10 for k in range(180)),
            max(
                k
                for k in range(1, 30)
                if all(not 0 <= (pi / 2 + j * pi - pi / 8) / k <= pi / 12 for j in range(4))
            ),
            spread([3 + 2 * tan(3 * x - pi / 4) for x in (0, pi / 12, pi / 6)]),
        ),
    }


EXPECTED = expected_checks()


def test_all_self_checks_have_an_independent_calculation():
    assert EXPECTED.keys() == GUIDES.keys()
    assert all(len(EXPECTED[topic]) == len(methods) for topic, methods in GUIDES.items())


@pytest.mark.parametrize(
    ("guide", "expected"),
    [
        pytest.param(guide, value, id=guide.title)
        for topic, entries in GUIDES.items()
        for guide, value in zip(entries, EXPECTED[topic], strict=True)
    ],
)
def test_volume_one_self_check(guide, expected):
    answer = numeric_answer(guide.check.answer)
    assert answer is not None, guide.check
    if isinstance(expected, float):
        assert isclose(answer, expected, rel_tol=1e-10, abs_tol=1e-10), guide.check
    else:
        assert answer == expected, guide.check
