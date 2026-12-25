"""Independently calculate a second, non-final quantity for each transfer."""

from fractions import Fraction as F
from itertools import product
from math import factorial, gcd, isqrt, prod
import re

import pytest

from deeptutor.services.practice.tutor_coach import numeric_answer
from deeptutor.services.practice.tutor_repairs_advanced import REPAIRS
from deeptutor.services.practice.tutor_workings_advanced import WORKINGS

_EXPECTED = {
    -13: (F(27, 3), F(48, 3)),
    -14: (
        min(range(-4, 5), key=lambda x: 3 * x * x),
        min(range(-4, 5), key=lambda x: 6 * (x - 1) ** 2),
    ),
    -15: (
        min(x for x in (-4, 2, 7) if (x + 5) * (x - 1) ** 2 * (x - 6) < 0),
        min(t for t in (1, 4, 8) if t * (t - 3) ** 2 * (t - 7) < 0),
    ),
    -16: (2 * 2, 3 * 2**2),
    -17: (F(46 + 2, 3), F(28 - 1, 3)),
    -18: (
        min(t for t in range(-10, 11) if 2 * t * 4 - t * t == 7),
        prod(t for t in range(-5, 6) if -t * t == -4),
    ),
    -19: (-1 * (-10), -3 * 2),
    -20: (isqrt((1 + 4 + 4) * (4 + 4 + 1)), isqrt(1 * (16 + 9))),
    -21: (5 * 0 + (-2) * 4 + 3 * 0, 6 - 1),
    -22: (2 * (-4) + 0 * 3, isqrt(1 * (25 + 144))),
    -23: (2 - (-1), 2 * (1 - 0) + 2 * (2 - 1) + 1 * (3 - 1)),
    -24: (4 - 4, 10 - 1),
    -25: (5 - (-4), 3 - 9),
    -26: (F(-3, 2), 3),
    -27: (abs(3 * (-1) - 4 * 2 + 1), abs(8 - 15 * (-6) + 4)),
    -28: ((4 + 4) ** 2 + (-8 - 7) ** 2, (5 + 1) ** 2 + (6 + 2) ** 2),
    -29: ((-8 // 2) ** 2 + (6 // 2) ** 2 - 9, (4 // 2) ** 2 + (-10 // 2) ** 2 + 20),
    -30: (abs(3 * (-3) - 4 * 2 - 8), abs(3 * 1 + 4 * 2 - 1)),
    -31: (-(-3), 5 - 1),
    -32: (17**2 - 8**2, 10**2 - 6**2),
    -33: ((-3 - 2) ** 2 + (11 + 1) ** 2, isqrt(8**2 + 15**2)),
    -34: (100 - 64, 169 - 144),
    -35: (F(24, 2), F(16, 2)),
    -36: (2 * isqrt(25), 2 * isqrt(36)),
    -37: (F(81, 25), F(36, 121)),
    -38: (-F(16, 4), -F(-8, 4)),
    -39: (-4, -(-2)),
    -40: (10 * 2, 4 * (-1)),
    -41: (-2 * (-1), -2 * 5),
    -42: ((2 * 3) ** 2 + (4 * 2) ** 2, (1 * 5) ** 2 + (-3 * 4) ** 2),
    -43: (2 * 1 + 1, sum(6 * n + 3 for n in (1, 2, 3))),
    -44: (2 * 1**2 + 3 * 1, (3**2 + 4 * 3 + 7) - (2**2 + 4 * 2 + 7)),
    -45: (4 * 5 - 9 - 5, 2 * 2 + 5 - 2),
    -46: (-F(1, 5 + 3), -F(2, 7 + 1)),
    -47: ((2**5 - 2 * 5) - 22, (3**2 - 2) - (3**1 - 1)),
    -48: (1 - 2, 1 - 3),
    -49: (-2, 4),
    -50: ((0 + 2) * (0 - 5), -isqrt(12 // 3)),
    -51: (F(6, 2), isqrt(3 // 3)),
    -52: (-1, -6),
    # The direct trip selects one of two alternatives. The trip with a
    # connection needs a choice on both legs, independently of route counts.
    -53: (4 + 6, 1),
    -54: (6 * 4, 2),
    -55: (7 - 1, 8 - 1),
    -56: (factorial(2), factorial(3)),
    -57: (4 - 1, 5 - 1),
    -58: (3 * (-1) ** 3, 2**2 * (-3) ** 2),
    -59: (
        sum(x + y == 9 for x, y in product(range(1, 7), repeat=2)),
        sum(x + y == 6 for x, y in product(range(1, 6), repeat=2)),
    ),
    -60: ((1 - F(1, 3)) * F(3, 10), (1 - F(3, 4)) * F(2, 5)),
    -61: ((1 - F(1, 4)) / 4, (1 - F(1, 10)) / 3),
    -62: (-6 * (1 - F(1, 4)), -6 * F(1, 4)),
    -63: (31 - 25, 76 - 80),
    -64: (F(3, 4) ** 2 * F(1, 4), F(1, 3) * F(2, 3) ** 3),
    -65: (45 - 17, 80 - 74),
    -66: (F(31, 10) - F(3841, 1000), F(124, 10) - F(10828, 1000)),
    -401: (
        sum(h >= 5 for h in (5, 5, 3)),
        min(
            (a + b + c + d, b)
            for a, b, c, d in product(range(1, 6), repeat=4)
            if [max(a, c), max(b, d), max(a, b), max(c, d)] == [5, 3, 3, 5]
        )[1],
    ),
    -402: (13 - 3, sum(1 < x and x + 1 <= 7 for x in range(1, 8))),
    -403: (13 - 1, 5 - 3),
    -404: (F(14 - (9 - 3), 2), F(10 - (4 + 2), 2)),
    -405: (F(12, 2), -F(4, 2)),
    -406: (3 * (-5), isqrt(16)),
    -407: (2 * 5, 2 * 4),
    -408: (F(3, 3 + 1), F(2, 3) ** 2),
    -409: (13**2 - 5**2, isqrt(10**2 - 6**2)),
    -410: (1 * (-4), (-3) * 4),
    -411: ((1 - 2) ** 3, (3 + 1) ** 3),
    -412: (2**3, 3 * 2),
    -413: (4 * 4, gcd(*((n - 1) * (n + 1) for n in range(3, 31, 2)))),
}


def test_all_advanced_transfers_have_workings():
    assert set(WORKINGS) == set(_EXPECTED) == set(REPAIRS)
    for qid, (labels, keys) in WORKINGS.items():
        assert len(labels) == len(keys) == len(REPAIRS[qid].variants) == 2


@pytest.mark.parametrize("qid", list(REPAIRS))
@pytest.mark.parametrize("index", [0, 1])
def test_intermediate_value_is_derived_and_distinct(qid: int, index: int):
    labels, keys = WORKINGS[qid]
    label = labels[index]
    variant = REPAIRS[qid].variants[index]
    assert 2 <= len(label) <= 80 and label.strip() == label
    assert not re.search(r"[\x00-\x1f]|答案|应填|[=＝]", label)
    assert label not in variant.prompt
    assert re.fullmatch(r"-?\d+(?:[/.]\d+)?", keys[index])
    value = numeric_answer(keys[index])
    assert value == _EXPECTED[qid][index]
    assert value != numeric_answer(variant.answer)
