"""Recompute auxiliary fields and final answers from the transfer problem inputs."""

from fractions import Fraction
from itertools import product
from math import comb, isqrt
import re

from deeptutor.services.practice.tutor_coach import numeric_answer
from deeptutor.services.practice.tutor_repairs_focus import REPAIRS as FOCUS
from deeptutor.services.practice.tutor_repairs_focus import WORKINGS as PRESENT
from deeptutor.services.practice.tutor_repairs_reviewed import REPAIRS as REVIEWED
from deeptutor.services.practice.tutor_workings_reviewed import WORKINGS


def test_each_remaining_transfer_has_a_separate_numeric_step():
    assert not (WORKINGS.keys() & PRESENT.keys())
    assert (WORKINGS.keys() | PRESENT.keys()) == (FOCUS.keys() | REVIEWED.keys())
    assert len(WORKINGS) == 24
    repairs = FOCUS | REVIEWED
    for key, (label, answers) in WORKINGS.items():
        assert 2 <= len(label) <= 80 and label == label.strip()
        assert not re.search(r"(?:答案|结果|应填|等于|[=＝])\s*[-+−\d]", label)
        assert len(answers) == 2
        for assignment, value in zip(repairs[key].variants, answers, strict=True):
            intermediate = numeric_answer(value)
            assert intermediate is not None and intermediate != numeric_answer(assignment.answer)
            assert label != assignment.prompt and assignment.why not in label


def _check(key, expected):
    repair = (FOCUS | REVIEWED)[key]
    _, workings = WORKINGS[key]
    for variant, work, (reason, result) in zip(repair.variants, workings, expected, strict=True):
        assert numeric_answer(work) == reason, (repair.method, variant.prompt)
        assert numeric_answer(variant.answer) == result, (repair.method, variant.prompt)


def _root(n):
    r = isqrt(n)
    assert r * r == n
    return r


def test_paper_transfers_recomputed_by_method():
    # Reconstruct progressions by a search over integral differences for the two
    # systems, keeping the input row coefficients separate from the answers.
    def solve(first, second, rhs):
        return next(
            d
            for u, d in product(range(1, 32), range(-10, 11))
            if tuple(sum(u + (i - 1) * d for i in row) for row in (first, second)) == rhs
        )

    def total(values, score, deleted):
        return score(*deleted), sum(
            score(x, y) for x, y in product(values, repeat=2) if (x, y) != deleted
        )

    # At a positive maximum M of u/v, u' = M v'. In these examples
    # v = exp(kx+b) + c, so v' = k exactly where kx + b = 0.
    def stationary(slope, maximum, k, b):
        derivative = Fraction(slope, maximum)
        assert derivative == k
        return derivative, Fraction(-b, k)

    expected = {
        "用项号差数间隔": (
            (6 - 18, Fraction(6 - 18, 9 - 5)),
            (51 - 26, Fraction(51 - 26, 8 - 3)),
        ),
        "把各项写成首项与公差后消元": (
            (sum(i - 1 for i in (2, 5)), solve((2, 5), (1, 1, 3, 3), (40, 44))),
            (sum(i - 1 for i in (1, 4)), solve((1, 4), (2, 3, 4, 5), (31, 58))),
        ),
        "从等差数列的均值反推公差上界": (
            (100 // 5, Fraction(100 // 5 - 6, 2)),
            (256 // 8, max(d for d in range(32) if 256 - sum(k * d for k in range(8)) >= 8 * 12)),
        ),
        "用切点处的导数求斜率": (
            (Fraction(-15, 3), 4 - Fraction(15, 3)),
            (Fraction(12, 2), 3 + Fraction(12, 2)),
        ),
        "由抛物线上的点确定焦点坐标": (
            (Fraction(6**2, -6), Fraction(6**2, 4 * -6)),
            (Fraction(12**2, 8), Fraction(12**2, 4 * 8)),
        ),
        "联立最大值条件与驻点条件": (stationary(2, 2, 1, 2), stationary(3, 1, 3, -12)),
        "先用对称性求总和，再扣除被删项": (
            total((-4, -1, 1, 4), lambda x, y: x + y, (-4, -1)),
            total((-3, 0, 3), lambda x, y: 2 * x - y, (3, -3)),
        ),
        "先用顶点确定实半轴，再代点求虚半轴平方": (
            (2**2, Fraction(12**2 * 2**2, 6**2 - 2**2)),
            (3**2, Fraction(5**2 * 3**2, 6**2 - 3**2)),
        ),
        "从双曲线方程读出渐近线的斜率": (
            (_root(196), _root(196) / Fraction(7, 3)),
            (_root(64), Fraction(_root(64), _root(36))),
        ),
        "先对齐指数，再数选取位置": (
            (2 * 3, comb(8, 2 * 3)),
            (3 * 1, comb(9, 3 * 1)),
        ),
        "把相切条件化成点到直线的距离方程": (
            (-3, 2 * 4 * (-3)),
            (1 + 6, 2 * 5 * (1 + 6)),
        ),
        "固定同组成员，再拆开必须分组的一对": (
            (10 - 2 - 2, 2 * comb(10 - 4, 5 - 3)),
            (12 - 2 - 2, 2 * comb(12 - 4, 6 - 3)),
        ),
        "把虚实轴长之比代入离心率平方": (
            (11, 1 + 11),
            (Fraction(8, 6) ** 2, Fraction(3**2 + 4**2, 3**2)),
        ),
        "垂直于实轴的焦点弦与勾股定理": (
            (16 // 2, _root(17**2 - (16 // 2) ** 2)),
            (14 // 2, _root(25**2 - (14 // 2) ** 2)),
        ),
    }
    by_method = {r.method: key for key, r in REVIEWED.items()}
    assert len(by_method) == len(REVIEWED)
    assert by_method.keys() == expected.keys()
    for name, cases in expected.items():
        _check(by_method[name], cases)


def test_focus_transfers_recomputed_by_question():
    def final_e_squared(cosine):
        # At the minimum, both focal radii equal the semi-major axis.
        return 2 * (1 + cosine), (1 - cosine) / 2

    expected = {
        -2: ((10 - 4, Fraction(4 - 28, 10 - 4)), (12 - 5, Fraction(35 - 21, 12 - 5))),
        -4: (((-3) ** 2, (-3) ** 3), ((-2) ** 2, (-2) ** (6 - 2))),
        -6: ((Fraction(128, -2), -4), (Fraction(3, 81), Fraction(1, 3))),
        -7: ((169 - 25, _root(169 - 25)), (289 - 64, -_root(289 - 64))),
        -8: ((16 // 2, _root(17**2 - 8**2)), (14 // 2, _root(25**2 - 7**2))),
        -9: ((0, -Fraction(7, 3) / 2), (0, Fraction(9, 2))),
        -12: ((18 + 4, Fraction(18 - 4, 18 + 4)), (3 + 7, Fraction(7 - 3, 7 + 3))),
        -503: (
            (len(range(3, 10)), sum(Fraction(14, 2) for _ in range(3, 10))),
            (len(range(7, 19)), sum(Fraction(5, 2) for _ in range(7, 19))),
        ),
        -504: ((_root(4), _root(36) - _root(4)), (_root(9), _root(64) - _root(9))),
        -506: (final_e_squared(Fraction(0)), final_e_squared(Fraction(1, 2))),
    }
    assert expected.keys() == FOCUS.keys() - PRESENT.keys()
    for key, cases in expected.items():
        _check(key, cases)
    for quotient, ratio in expected[-6]:
        assert ratio**3 == quotient
