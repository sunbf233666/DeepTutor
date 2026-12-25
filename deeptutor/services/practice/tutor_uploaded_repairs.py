"""Narrow, local self-checks for numeric questions on a learner's own paper.

Only accept a complete supported statement, a matching primary topic and a
unique result matching the personal key. Never grade a student from PDF text.
"""

from __future__ import annotations

from fractions import Fraction
from math import comb, isqrt, perm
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
_DOT = re.compile(
    rf"(?:已知)?向量a=\({_NUMBER},{_NUMBER}\),b=\({_NUMBER},{_NUMBER}\),"
    r"(?:则|求)(?:向量)?a与b的数量积(?:为)?"
)
_POLYNOMIAL = rf"f\(x\)={_NUMBER}x\^2\+{_NUMBER}x\+{_NUMBER}"
_QUADRATIC = re.compile(rf"(?:已知)?二次函数{_POLYNOMIAL},(?:则|求)f\({_NUMBER}\)=")
_DERIVATIVE = re.compile(rf"(?:已知)?函数{_POLYNOMIAL},(?:则|求)在x={_NUMBER}处的导数(?:为)?")
_MODULUS = re.compile(rf"(?:已知)?复数z={_NUMBER}\+{_NUMBER}i,(?:则|求)(?:该)?复数的模(?:为)?")
_PYRAMID = re.compile(
    rf"(?:已知)?三棱锥的底面积为{_NUMBER},高为{_NUMBER},(?:则|求)(?:该三棱锥的)?体积(?:为)?"
)
_MEAN = re.compile(
    rf"甲组{_NUMBER}人的平均分为{_NUMBER},乙组{_NUMBER}人的平均分为{_NUMBER},"
    r"(?:则|求)两组全部成绩的平均数(?:为)?"
)
_CHOOSE = re.compile(rf"从{_NUMBER}名不同的学生中选出3人组成小组,不计顺序,选法总数为")
_ORDER = re.compile(rf"从{_NUMBER}名不同的学生中选出3人排成一列,排列总数为")
_CONDITIONAL = re.compile(
    rf"在{_NUMBER}个等可能的结果中,仅甲发生的有{_NUMBER}个,甲乙同时发生的有{_NUMBER}个,"
    r"(?:则|求)甲发生时乙发生的条件概率(?:为)?"
)
_VARIANCE = re.compile(
    rf"(?:已知)?一组数据为{_NUMBER},{_NUMBER},{_NUMBER},{_NUMBER},(?:则|求)这组数据的方差(?:为)?"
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
        or question.get("personal_key") is not True
        or not isinstance(question.get("tags"), (list, tuple))
        or not question["tags"]
        or not isinstance(key, str)
        or not isinstance(text, str)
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
    if question.get("kind") == "单选题" and re.fullmatch("[A-D]", key):
        options = _CHOICES.fullmatch(data)
        if not options:
            return None
        values = [numeric_answer(s) for s in options.groups()[1:]]
        if None in values or len(set(values)) != 4:
            return None
        return options[1], values["ABCD".index(key)]
    if question.get("kind") == "填空题":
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


def _transfer(
    target: Fraction | int,
    expected: Fraction,
    *,
    method: str,
    step: Check,
    hint: str,
    reteach: str,
    label: str,
    variants: tuple[tuple[str, Check], ...],
    wrong_line: str,
    feedback: str,
) -> Match | None:
    """Keep only genuinely different transfers. Evidence must be the exact false line."""
    if target != expected or numeric_answer(step.answer) == expected:
        return None
    pairs = [(work, task) for work, task in variants if numeric_answer(task.answer) != expected]
    if len(pairs) < 2:
        return None
    working, questions = zip(*pairs[:2], strict=True)
    return Match(
        Repair(method, step, hint, reteach, questions),
        label,
        working,
        re.escape(wrong_line).replace("×", "[×*·]"),
        feedback,
    )


def _dot(a: int, b: int, c: int, d: int, expected: Fraction) -> Match | None:
    cross = a * d + b * c
    if cross == expected:
        return None
    return _transfer(
        a * c + b * d,
        expected,
        method="同一坐标相乘，再把两项相加",
        step=Check(
            f"向量 a=({a},{b})，b=({c},{d})。先算两个横坐标的乘积。",
            str(a * c),
            f"取每对括号里的第一个数，得到 {a}×{c}＝{a * c}。",
        ),
        hint="先把两个向量上下对齐，每一列对应同一个坐标方向。",
        reteach="例如 (2,−1) 与 (3,4)，横坐标乘积为 6，纵坐标乘积为 −4。两项相加，数量积为 2。",
        label="两个横坐标的乘积",
        variants=(
            (
                "15",
                Check("求向量 (3,2) 与 (5,4) 的数量积。", "23", "横向得 15，纵向得 8，和为 23。"),
            ),
            (
                "-8",
                Check(
                    "力向量为 (4,3)，位移向量为 (−2,6)。求二者的数量积。",
                    "10",
                    "4×(−2)＝−8，3×6＝18，相加得 10。",
                ),
            ),
            (
                "14",
                Check(
                    "有向线段的坐标分别是 (7,−1) 与 (2,5)，求它们的数量积。",
                    "9",
                    "横向得 14，纵向得 −5，合计 9。",
                ),
            ),
        ),
        wrong_line=f"a·b={a}×{d}+{b}×{c}={cross}",
        feedback="这一步把横坐标与纵坐标交叉相乘了。请先确认两个向量的第一列。",
    )


def _quadratic(a: int, b: int, c: int, x: int, expected: Fraction) -> Match | None:
    if x == 1:
        return None
    quadratic = a * x**2
    return _transfer(
        quadratic + b * x + c,
        expected,
        method="二次函数求值时先算平方，再乘系数",
        step=Check(
            f"在 x＝{x} 处，只计算二次项 {a}x² 的值。",
            str(quadratic),
            f"先算 {x}²＝{x**2}，再乘 {a}，二次项为 {quadratic}。",
        ),
        hint="平方号只管它下面的 x。先把代入的数写两遍相乘。",
        reteach="例如 g(t)＝3t²＋t−2。取 t＝2，二次项是 3×4＝12，再加 2 并减 2，得到 12。",
        label="带系数的二次项的值",
        variants=(
            (
                "18",
                Check("若 g(x)＝2x²−x＋4，求 g(3)。", "19", "二次项为 2×9＝18，再算 18−3＋4＝19。"),
            ),
            (
                "20",
                Check(
                    "某装置的读数为 R(t)＝5t²＋3t−1。求 t＝2 时的读数。",
                    "25",
                    "5×2²＝20，读数为 20＋6−1＝25。",
                ),
            ),
            (
                "48",
                Check(
                    "已知 h(u)＝3u²＋2u＋1，求 h(−4)。",
                    "41",
                    "3×(−4)²＝48，故 h(−4)＝48−8＋1＝41。",
                ),
            ),
        ),
        wrong_line=f"f({x})={a}×{x}+{b}×{x}+{c}={a * x + b * x + c}",
        feedback="二次项代入时漏了平方。请把二次项和一次项分开核算。",
    )


def _derivative(a: int, b: int, c: int, x: int, expected: Fraction) -> Match | None:
    return _transfer(
        2 * a * x + b,
        expected,
        method="二次项求导先乘原指数，再把次数降一",
        step=Check(
            f"对 f(x)＝{a}x²＋{b}x＋{c} 求导。先只填导函数中 x 的系数。",
            str(2 * a),
            f"{a}x² 求导为 {a}×2x，故导函数中 x 的系数是 {2 * a}。",
        ),
        hint="用幂函数求导法则，把原来的指数乘到系数上，再把指数减一。",
        reteach="例如 g(t)＝4t²＋3t−7，先求导得 8t＋3。常数的导数为 0，在 t＝2 处导数为 19。",
        label="导函数中一次项的系数",
        variants=(
            (
                "10",
                Check(
                    "求 g(x)＝5x²−3x＋2 在 x＝2 处的导数。", "17", "导函数为 10x−3，代入 2 得 17。"
                ),
            ),
            (
                "4",
                Check(
                    "位移 s(t)＝2t²＋5t＋3，求 t＝4 时的瞬时速度。",
                    "21",
                    "速度为 4t＋5，t＝4 时为 21。",
                ),
            ),
            (
                "14",
                Check(
                    "曲线 y＝7x²＋x−4 在横坐标为 −1 的点处切线斜率是多少？",
                    "-13",
                    "导函数为 14x＋1，代入 −1 得 −13。",
                ),
            ),
        ),
        wrong_line=f"f'({x})={a}×{x}+{b}={a * x + b}",
        feedback="二次项降为一次项时漏乘了原来的指数。先写出导函数再代入。",
    )


def _modulus(a: int, b: int, expected: Fraction) -> Match | None:
    square = a * a + b * b
    radius = isqrt(square)
    if radius**2 != square:
        return None
    return _transfer(
        radius,
        expected,
        method="实部与虚部分别平方，求和后开正平方根",
        step=Check(
            f"已知 z＝{a}＋{b}i，先求模的平方 |z|²。",
            str(square),
            f"复平面的两个坐标分别是 {a}、{b}，平方和为 {a * a}＋{b * b}＝{square}。",
        ),
        hint="把复数画成平面上的点，横向和纵向是直角三角形的两条直角边。",
        reteach="例如 z＝−3＋4i，模平方为 (−3)²＋4²＝25。模是点到原点的距离，取非负平方根 5。",
        label="所求模的平方",
        variants=(
            ("289", Check("求复数 8−15i 的模。", "17", "模平方为 64＋225＝289，模为 17。")),
            (
                "625",
                Check(
                    "复平面中的点 (−7,24) 对应复数 w。求 |w|。",
                    "25",
                    "模平方为 49＋576＝625，开方得 25。",
                ),
            ),
            (
                "100",
                Check(
                    "复数的实部为 6，虚部为 −8。求它的模。",
                    "10",
                    "平方和为 36＋64＝100，所以模为 10。",
                ),
            ),
        ),
        wrong_line=f"|z|={a}+{b}={a + b}",
        feedback="把两条直角边直接相加得不到到原点的距离。请先用勾股定理求模平方。",
    )


def _pyramid(area: int, height: int, expected: Fraction) -> Match | None:
    prism = area * height
    return _transfer(
        Fraction(prism, 3),
        expected,
        method="先求同底等高的柱体体积，再取三分之一",
        step=Check(
            f"与原三棱锥同底等高的三棱柱，底面积为 {area}，高为 {height}。这个柱体的体积是多少？",
            str(prism),
            f"柱体体积是底面积乘高，得到 {area}×{height}＝{prism}。",
        ),
        hint="本步只算柱体。区分底面积和底边长，确认使用的是垂直高度。",
        reteach="底面积为 12、高为 5 的柱体体积是 60。与它同底等高的锥体占三分之一，所以锥体体积为 20。",
        label="同底等高的柱体体积",
        variants=(
            (
                "72",
                Check(
                    "四棱锥高为 8，底面积为 9，求它的体积。",
                    "24",
                    "柱体体积为 9×8＝72，锥体体积为 72÷3＝24。",
                ),
            ),
            (
                "90",
                Check(
                    "一座锥形沙堆的底面积为 15 平方米，垂直高度为 6 米。体积是多少立方米？",
                    "30",
                    "同底等高的柱体体积为 90，锥体体积为 90÷3＝30。",
                ),
            ),
            (
                "120",
                Check(
                    "三棱锥的底面积为 24，高为 5，求体积。",
                    "40",
                    "24×5＝120 是柱体体积，再除以 3 得 40。",
                ),
            ),
        ),
        wrong_line=f"v={area}×{height}={prism}",
        feedback="这一行只算到了同底等高柱体的体积。检查锥体与柱体的体积比例。",
    )


def _mean(n: int, a: int, m: int, b: int, expected: Fraction) -> Match | None:
    if n == m or a == b:
        return None
    total = n * a + m * b
    unweighted = str((a + b) // 2) + (".5" if (a + b) % 2 else "")
    return _transfer(
        Fraction(total, n + m),
        expected,
        method="加权平均先还原两组的总分",
        step=Check(
            f"甲组 {n} 人平均 {a} 分，乙组 {m} 人平均 {b} 分。两组所有人的总分是多少？",
            str(total),
            f"两组总分分别为 {n * a} 和 {m * b}，合计 {total}。",
        ),
        hint="先用每组人数乘这一组的平均分。两组的人数不同，不能把两组视为同样的权重。",
        reteach="两人平均 60 分，三人平均 80 分。总分为 2×60＋3×80＝360，五人平均分为 360÷5＝72。",
        label="两组合计的总量",
        variants=(
            (
                "560",
                Check(
                    "甲队 3 人平均 60 分，乙队 5 人平均 76 分。两队合并平均分是多少？",
                    "70",
                    "总分 180＋380＝560，共 8 人，平均 70 分。",
                ),
            ),
            (
                "135",
                Check(
                    "4 人平均读了 10 页，另外 5 人平均读了 19 页。这 9 人平均读了多少页？",
                    "15",
                    "总页数 40＋95＝135，平均 135÷9＝15 页。",
                ),
            ),
            (
                "420",
                Check(
                    "甲车装 6 箱，每箱平均重 40 千克。乙车装 4 箱，每箱平均重 45 千克。全部货物平均每箱重多少千克？",
                    "42",
                    "总重 240＋180＝420 千克，共 10 箱，平均 42 千克。",
                ),
            ),
        ),
        wrong_line=f"平均数=({a}+{b})/2={unweighted}",
        feedback="两个平均分直接相加再除以 2，忽略了两组人数的差异。请先还原两组总分。",
    )


def _choose(n: int, expected: Fraction) -> Match | None:
    if n < 4:
        return None
    ordered = perm(n, 3)
    return _transfer(
        comb(n, 3),
        expected,
        method="先按顺序选三人，再消去同一组的重复排列",
        step=Check(
            f"从 {n} 名不同的学生中依次选 3 人，暂时区分先后且不能重复选。共有多少种有序结果？",
            str(ordered),
            f"每选走一人，下一次少一个选择，故为 {n}×{n - 1}×{n - 2}＝{ordered}。",
        ),
        hint="先给三个名额编号。分别数一数第一个、第二个、第三个名额还剩多少人可以选。",
        reteach=(
            "从 4 人中选 3 人，按顺序有 4×3×2＝24 种。同一个小组能写出 3×2×1＝6 种顺序，所以只有 24÷6＝4 组。"
            if n != 4
            else "从 9 张卡片中选 3 张，按顺序有 9×8×7＝504 种。同一组三张可以重排 6 次，所以有 504÷6＝84 组。"
        ),
        label="先后有别时的有序结果数",
        variants=(
            (
                "60",
                Check(
                    "从 5 本不同的书中选 3 本带走，不区分先后。共有几种选法？",
                    "10",
                    "按顺序有 5×4×3＝60 种，每组重复 6 次，故有 10 组。",
                ),
            ),
            (
                "210",
                Check(
                    "7 位同学选 3 位参加讨论，不分职务。共有几种小组？",
                    "35",
                    "依次选有 7×6×5＝210 种，消去组内排列后有 35 组。",
                ),
            ),
            (
                "120",
                Check(
                    "6 种不同花色中选 3 种制成色卡，不分次序。共有几种选法？",
                    "20",
                    "有序结果共 6×5×4＝120 种，每组三种花色有 6 种顺序，所以有 20 组。",
                ),
            ),
        ),
        wrong_line=f"组合数={n}×{n - 1}×{n - 2}={ordered}",
        feedback="这一步把同一小组的不同先后顺序分别计入了选法。请先数出有序结果，再消去重复。",
    )


def _order(n: int, expected: Fraction) -> Match | None:
    if n < 4:
        return None
    return _transfer(
        perm(n, 3),
        expected,
        method="分位置计数，每选走一人就少一个候选",
        step=Check(
            f"从 {n} 名不同学生中先排好第一位和第二位，不能重复用人。只看这两位，共有多少种排法？",
            str(perm(n, 2)),
            f"第一位有 {n} 种选择，第二位还有 {n - 1} 种。按顺序相乘得到 {perm(n, 2)}。",
        ),
        hint="把第一位选中的人从名单里划掉，再决定第二位。",
        reteach=(
            "从 4 名选手中排出前三名且不并列。前两名有 4×3＝12 种，第三名剩 2 人可选，共 24 种。"
            if n != 4
            else "从 9 本不同的书中取 3 本依次排开。前两个位置有 9×8＝72 种，第三个位置剩 7 本，共 504 种。"
        ),
        label="先排好前两个不同位置的方式数",
        variants=(
            (
                "20",
                Check(
                    "5 名选手决出无并列的前三名，共有多少种名次结果？",
                    "60",
                    "前两名有 5×4＝20 种，再乘第三名剩下的 3 种，得到 60。",
                ),
            ),
            (
                "30",
                Check(
                    "6 本不同的书中选 3 本依次放在左、中、右三个位置，有多少种排法？",
                    "120",
                    "左、中位置共有 6×5＝30 种，右边剩 4 本，共 120 种。",
                ),
            ),
            (
                "56",
                Check(
                    "从 8 名志愿者中安排三人依次发言，每人只上台一次，有多少种安排？",
                    "336",
                    "先排前两位有 8×7＝56 种，再乘 6，得到 336。",
                ),
            ),
        ),
        wrong_line=f"排列总数={n}×{n}×{n}={n**3}",
        feedback="这里每个位置都保留了全部候选，相当于允许同一名学生重复站位。请逐位减少人数。",
    )


def _conditional(total: int, only: int, both: int, expected: Fraction) -> Match | None:
    eligible = only + both
    if eligible >= total:
        return None
    return _transfer(
        Fraction(both, eligible),
        expected,
        method="已知甲发生，先把样本空间缩小到甲",
        step=Check(
            f"仅甲发生的有 {only} 个，甲乙同时发生的有 {both} 个。已知甲发生，一共保留多少个等可能结果？",
            str(eligible),
            f"只发生甲和两者同时发生都满足条件，且两类互斥，所以保留 {only}＋{both}＝{eligible} 个。",
        ),
        hint="从全部结果里划去甲没有发生的情形。甲和乙都发生的结果也要留下。",
        reteach="20 人中有 7 人学过琴，其中 2 人也学过画。从 20 人中等可能选一人，已知此人学过琴，就只看这 7 人，学过画的概率为 2/7。",
        label="按已知条件筛选后保留的结果数",
        variants=(
            (
                "15",
                Check(
                    "班里仅会游泳的有 9 人，既会游泳又会滑冰的有 6 人。从全班等可能抽一人，已知会游泳，求也会滑冰的概率。",
                    "2/5",
                    "会游泳的有 9＋6＝15 人，其中 6 人也会滑冰，概率是 6/15＝2/5。",
                ),
            ),
            (
                "12",
                Check(
                    "从一批卡片中等可能取一张。7 张只有红标记，5 张同时带红蓝两种标记，其余无红标记。已知有红标记，求也有蓝标记的概率。",
                    "5/12",
                    "保留带红标记的 7＋5＝12 张，其中 5 张也有蓝标记，故概率为 5/12。",
                ),
            ),
            (
                "20",
                Check(
                    "某队仅参加短跑的有 8 人、短跑和跳远都参加的有 12 人，其余不参加短跑。等可能选一人，已知参加短跑，求也参加跳远的概率。",
                    "3/5",
                    "短跑组有 8＋12＝20 人，兼项者为 12 人，所以概率为 12/20＝3/5。",
                ),
            ),
        ),
        wrong_line=f"条件概率={both}/{total}",
        feedback="这一步仍以全部结果为分母。已知甲发生后，请先圈出仍可能出现的结果。",
    )


def _variance(a: int, b: int, c: int, d: int, expected: Fraction) -> Match | None:
    data = (a, b, c, d)
    mean = Fraction(sum(data), 4)
    deviation = sum((x - mean) ** 2 for x in data)
    if not deviation:
        return None
    return _transfer(
        deviation / 4,
        expected,
        method="按高中描述统计的定义求方差，离差平方和除以数据个数",
        step=Check(
            f"数据为 {a}、{b}、{c}、{d}。计算各项离差之前，先求这四个数的平均数。",
            str(mean),
            f"把四个数相加得到 {sum(data)}，再除以 4，得平均数 {mean}。",
        ),
        hint="先把四个数等分成四份。各数减这个平均数后，四个差相加应为零。",
        reteach="例如数据 1、2、3、6，均值为 3。离差平方和为 4＋1＋0＋9＝14。按分母为 4 的方差定义，得到 14/4＝7/2。",
        label="先填这组数据的平均数",
        variants=(
            (
                "6",
                Check(
                    "四次得分为 3、5、7、9，按分母为 4 计算方差。",
                    "5",
                    "均值 6。离差平方和 9＋1＋1＋9＝20，方差为 5。",
                ),
            ),
            (
                "5",
                Check(
                    "四次读数为 3、3、7、7，按分母为 4 计算方差。",
                    "4",
                    "均值 5，四项离差平方都是 4，方差为 4。",
                ),
            ),
            (
                "8",
                Check(
                    "一组测量值为 5、7、8、12，按分母为 4 计算方差。",
                    "13/2",
                    "均值 8，离差平方和 9＋1＋0＋16＝26，故方差为 13/2。",
                ),
            ),
        ),
        wrong_line=f"方差={deviation}/3"
        if deviation.denominator == 1
        else rf"方差=({deviation})/3",
        feedback="这组数据有四个数，按本题使用的高中方差定义，应检查离差平方和所除的个数。",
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
        ("向量数量积", _DOT, _dot),
        ("二次函数", _QUADRATIC, _quadratic),
        ("导数运算", _DERIVATIVE, _derivative),
        ("复数的模", _MODULUS, _modulus),
        ("几何体体积", _PYRAMID, _pyramid),
        ("平均数", _MEAN, _mean),
        ("组合", _CHOOSE, _choose),
        ("排列", _ORDER, _order),
        ("条件概率", _CONDITIONAL, _conditional),
        ("方差与标准差", _VARIANCE, _variance),
    ):
        if topic == question["tags"][0] and (result := pattern.fullmatch(stem)):
            return build(*map(int, result.groups()), expected)
    return None
