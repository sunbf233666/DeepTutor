"""Narrow, local self-checks for numeric questions on a learner's own paper.

Only accept a complete supported statement, a matching primary topic and a
unique result matching the personal key. Never grade a student from PDF text.
"""

from __future__ import annotations

from fractions import Fraction
from math import isqrt
import re
from typing import NamedTuple
import unicodedata

from .tutor_coach import numeric_answer
from .tutor_guide_types import Check, Repair


class Match(NamedTuple):
    repair: Repair
    label: str
    workings: tuple[str, ...]
    wrong_line: str
    feedback: str


_NUMBER = r"([1-9][0-9]?)"
_CONDITION = r"(?:已知)?(?:一个)?"
_SUM = re.compile(
    _CONDITION
    + rf"等差数列的?首项为{_NUMBER},公差为{_NUMBER},(?:则|求)(?:该数列的?)?前{_NUMBER}项(?:的)?和(?:为)?"
)
_TERM = re.compile(
    _CONDITION
    + rf"等比数列的?首项为{_NUMBER},公比为{_NUMBER},(?:则|求)(?:该数列的?)?第{_NUMBER}项(?:为)?"
)
_ELLIPSE = re.compile(
    _CONDITION
    + rf"椭圆的?长半轴长为{_NUMBER},短半轴长为{_NUMBER},(?:则|求)(?:该椭圆的?)?离心率(?:为)?"
)
_OPTION = r"([0-9]{1,10}(?:/[1-9][0-9]{0,8}|\.[0-9]{1,8})?)"
_CHOICES = re.compile(
    r"(.+?)\(\)[。.]?" + "".join(letter + r"[.、]" + _OPTION for letter in "ABCD")
)


def _statement(question: dict) -> tuple[str, Fraction] | None:
    text = question.get("text") or ""
    key = question.get("answer") or ""
    if (
        question.get("source") != "paper"
        or not question.get("personal_key")
        or not question.get("tags")
        or not key
        or not 8 <= len(text) <= 600
        or any(ch.isdigit() and ch not in "0123456789０１２３４５６７８９" for ch in text)
    ):
        return None
    data = unicodedata.normalize("NFKC", text).strip()
    # Lost punctuation between two numbers must not silently join their digits.
    if re.search(r"[0-9]\s+[0-9]", data):
        return None
    data = "".join(data.split()).rstrip("。.")
    prefix = re.match(r"(?:\(([0-9]{1,3})\)|([0-9]{1,3})[.、])", data)
    if prefix:
        if int(prefix[1] or prefix[2]) != question.get("number"):
            return None
        data = data[prefix.end() :]
    if question["kind"] == "单选题" and re.fullmatch("[A-D]", key):
        options = _CHOICES.fullmatch(data)
        if not options:
            return None
        values = [numeric_answer(s) for s in options.groups()[1:]]
        if None in values or len(set(values)) != 4:
            return None
        return options[1], values["ABCD".index(key)]
    if question["kind"] == "填空题":
        value = numeric_answer(key)
        if value is not None and (blank := re.fullmatch(r"(.+?)_{2,}", data)):
            return blank[1], value
    return None


def _arithmetic(a: int, d: int, n: int, expected: Fraction) -> Match | None:
    last = a + (n - 1) * d
    if n < 3 or n * (a + last) != 2 * expected:
        return None
    variants = []
    working = []
    cases = (
        (12, 3, 5, "礼堂第一排有 12 个座位，每往后一排多 3 个。前 5 排共多少个座位？"),
        (5, 2, 4, "骑行第一天走了 5 千米，以后每天比前一天多骑 2 千米。前 4 天共骑多少千米？"),
        (10, 4, 6, "第一轮搭积木用了 10 块，以后每轮多用 4 块。6 轮共用了多少块？"),
    )
    for first, diff, count, prompt in cases:
        end = first + (count - 1) * diff
        total = count * (first + end) // 2
        if (a, d, n) == (first, diff, count):
            continue
        working.append(str(end))
        variants.append(
            Check(
                prompt,
                str(total),
                f"末项＝{first}＋({count}−1)×{diff}＝{end}。总和＝{count}×({first}＋{end})÷2＝{total}。",
            )
        )
    return Match(
        Repair(
            "由间隔求末项，再用首尾配对求和",
            Check(
                f"首项为 {a}，公差为 {d}。先不求和，只求第 {n} 项的值。",
                str(last),
                f"相邻两项间才增加一次。末项＝{a}＋({n}−1)×{d}＝{last}。",
            ),
            "把第 1 项和第 2 项写出来，数一数两项之间用了几次公差。",
            "例如 2、5、8 共有三项，只有两个间隔。末项是 2＋2×3＝8。把数列倒过来逐列相加，每对都是 10，两行共有 3 对，一行的和为 3×10÷2＝15。",
            tuple(variants[:2]),
        ),
        "先填末项",
        tuple(working[:2]),
        rf"a{n}={a}\+{n}[x×*·]{d}(?:={a + n * d})?",
        "这一行多加了一次公差。请从首项开始，只数相邻两项之间的间隔。",
    )


def _ellipse(a: int, b: int, expected: Fraction) -> Match | None:
    if a <= b:
        return None
    c = isqrt(a * a - b * b)
    if c * c != a * a - b * b or Fraction(c, a) != expected:
        return None
    cases = (
        (13, 5, "椭圆形花坛的长轴长 26 米、短轴长 10 米。它的离心率是多少？"),
        (17, 8, "椭圆的两个顶点分别为 (0,17) 与 (8,0)，中心为原点，轴沿坐标轴。求离心率。"),
        (25, 7, "椭圆形桌面的长半轴长 25、短半轴长 7。求离心率。"),
    )
    variants = []
    working = []
    for major, minor, prompt in cases:
        half = isqrt(major**2 - minor**2)
        if Fraction(half, major) == expected:
            continue
        working.append(str(half))
        variants.append(
            Check(
                prompt,
                f"{half}/{major}",
                f"a＝{major}，b＝{minor}，c²＝{major}²−{minor}²＝{half**2}，故 c＝{half}，e＝{half}/{major}。",
            )
        )
    return Match(
        Repair(
            "椭圆先求半焦距，再算离心率",
            Check(
                f"椭圆的 a＝{a}，b＝{b}。两个焦点到中心的距离相同，只填每个焦点到中心的距离 c。",
                str(c),
                f"c²＝a²−b²＝{a}²−{b}²＝{c * c}，c 取正数，得 {c}。",
            ),
            "先辨认长、短半轴。椭圆的 a²＝b²＋c²。开平方后再检查 c 是否小于 a。",
            "若长轴长 20、短轴长 16，先除以 2，得 a＝10，b＝8。半焦距 c＝√(100−64)＝6。离心率 e＝c/a＝3/5，介于 0 和 1 之间。",
            tuple(variants[:2]),
        ),
        "先填半焦距 c",
        tuple(working[:2]),
        rf"c\^2=(?:{a * a}\+{b * b}|{a}\^2\+{b}\^2)(?:={a * a + b * b})?",
        "平方关系用了加法。请重新辨认题目中的曲线，比较半焦距和长半轴的大小。",
    )


def _geometric(a: int, q: int, n: int, expected: Fraction) -> Match | None:
    if not (3 <= n <= 12 and 2 <= q <= 5) or a * q ** (n - 1) != expected:
        return None
    cases = (
        (2, 3, 4, "第一轮有 2 张卡片，每轮卡片数都是上一轮的 3 倍。第 4 轮有几张？"),
        (5, 2, 6, "第一张图有 5 个点，之后每张图的点数都翻倍。第 6 张有多少个点？"),
        (3, 2, 3, "第一组有 3 个方块，之后每组方块数翻倍。第 3 组有几个？"),
    )
    variants = []
    working = []
    for first, ratio, count, prompt in cases:
        if count == n:
            continue
        total = first * ratio ** (count - 1)
        working.append(str(count - 1))
        variants.append(
            Check(
                prompt,
                str(total),
                f"第 1 次已经有 {first}，再乘 {count}−1＝{count - 1} 次。结果为 {first}×{ratio}^{count - 1}＝{total}。",
            )
        )
    return Match(
        Repair(
            "从首项到第 n 项数清公比的指数",
            Check(
                f"已知首项为 {a}，公比为 {q}。要得到第 {n} 项，需要把首项连续乘几次公比？",
                str(n - 1),
                f"从第 1 项到第 {n} 项共跨 {n}−1＝{n - 1} 个间隔，每步乘一次公比。",
            ),
            "先写出从第 1 项到第 2 项的过程，注意首项本身没有乘公比。",
            "例如 4、12、36。第 1 项是 4，第 2 项是 4×3，第 3 项是 4×3²。第 n 项为 a₁ 乘以公比的 n−1 次方。",
            tuple(variants[:2]),
        ),
        "先填乘公比的次数",
        tuple(working[:2]),
        rf"a{n}={a}[x×*·]{q}\^{n}(?:={a * q**n})?",
        "指数直接用了项号。请检查从首项到目标项实际跨过的间隔数。",
    )


def match(question: dict) -> Match | None:
    statement = _statement(question)
    if not statement:
        return None
    stem, expected = statement
    for topic, pattern, build in (
        ("等差数列", _SUM, _arithmetic),
        ("离心率", _ELLIPSE, _ellipse),
        ("等比数列", _TERM, _geometric),
    ):
        if topic == question["tags"][0] and (result := pattern.fullmatch(stem)):
            return build(*map(int, result.groups()), expected)
    return None
