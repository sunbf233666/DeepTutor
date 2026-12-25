"""Check each added exercise by a separate calculation, including direct enumeration."""

from fractions import Fraction as F
from itertools import combinations, permutations, product
from math import comb, factorial, isqrt

import pytest

from deeptutor.services.practice.tutor_guide_types import Guide
from deeptutor.services.practice.tutor_guides_advanced import GUIDES as BASE
from deeptutor.services.practice.tutor_guides_elective import GUIDES

# Associate each calculation with the full method title, so callers can append or
# reorder lessons without silently changing which numerical check is being tested.
_EXPECTED = {
    # 空间向量法
    "不建系，沿四面体三条棱逐段拆向量": F(3, 3 + 2) - 2 * F(1, 2),
    "判断四点共面，检查三个系数的和": F(1 - 1 + 1, 1 + 2 + 1),
    # 异面直线所成角
    "平移一条棱，在三角形中读异面角": F(2 * (3**2 + 4**2) - 2 * 3**2, 2 * (3**2 + 4**2)),
    "非正交基底用点乘展开求角": F(abs(0 - 2), 2 * isqrt(4 + 4 - 4)),
    "已知异面角反求动点位置": -isqrt((13 - 1) ** 2 * 5**2 // (13**2 - 5**2)),
    # 线面角
    "沿垂足连出斜线在面上的影子": F(6, isqrt(5**2 + 12**2)),
    "直线绕底面定点转动，比较线面角大小": F(9, abs(8 - 3)),
    "同时知道两个投影角，反求第三个": F(isqrt(13**2 - 3**2 - 4**2), 13),
    # 二面角
    "垂直于棱的截面里用余弦定理": F(2 * (13**2 - 5**2) - 18**2, 2 * (13**2 - 5**2)),
    "从两个外法向量判断内部二面角": F(-12, isqrt(5**2 + 12**2)),
    "用三角形射影面积求两面的较小夹角": F(4 * 5, 2 * 26),
    # 空间距离
    "等体积法换底求点到斜面的距离": F(18 * 4, 24),
    "用公共垂直方向求异面直线距离": F(abs(3 * 1 - 4 * 8), isqrt(3**2 + 4**2)),
    # 直线方程
    "两轴截距有约束，先写截距式": 2 + 2 * 6,
    "过垂足的直线直接写点法式": 2 * F(1 + 5, 2) + 3 * F(2 + 8, 2),
    # 直线斜率
    "斜率已知，反求动点参数并排除重合点": 3 + 2,
    "用三点共线消掉斜率分母": F(3 * (-14), -6) - 1,
    "用差商把斜率范围变成代数最值": 2 * isqrt(2 * 8),
    # 两直线的夹角
    "用正切差公式避开倾斜角分类": abs((3 - F(1, 2)) / (1 + F(3, 2))),
    "已知夹角反求两条候选直线": F(3 + 1, 1 - 3) + F(3 - 1, 1 + 3),
    "用到两直线的距离相等找角平分线": F(5, isqrt(5**2 + 12**2) - 12),
    # 点到直线的距离
    "用法向量求垂足与对称点": -2 - 2 * (-2) * F(4 + 4 + 2, 1 + 4),
    "把面积要求转成两条平行线": F(2 * 12, 3),
    "圆上点到直线的最远与最近距离": F(abs(9 + 4 + 7), 5) + isqrt(4),
    # 两点间距离
    "关于直线反射，折线拉直取最短": isqrt((10 + 2) ** 2 + (2 + 3) ** 2),
    "配成中点距离，求平方和最小值": 2 * F(2 + 6, 2) ** 2 + F((6 - 2) ** 2 + (5 + 1) ** 2, 2),
    "由距离比求轨迹，先平方再配方": F(3 * 8, abs(1 - 3**2)),
    # 圆的方程
    "三点定圆，作两条中垂线求圆心": F(1 + 4**2 - 3**2, 2 * 4),
    "与两坐标轴相切的圆，按象限写圆心": min(
        r for r in range(1, 25) if (r - 8) ** 2 + (4 - r) ** 2 == r * r
    ),
    # 直线与圆的位置关系
    "直线代入圆，用判别式数交点": isqrt(5 * (1 + 2**2)),
    "整束直线都经过定点，先看定点在圆内还是圆外": isqrt(3**2 + 4**2) + 1,
    "线段是否碰圆，先看垂足落在哪里": sum(-5 <= x <= 2 for x in (-isqrt(25 - 9), isqrt(25 - 9))),
    # 圆的切线
    "圆上点处用半径向量写切线": 4 * 5 + 3 * 1,
    "两个切点组成的弦，不必分别解切点": F(25, isqrt(12**2 + 5**2)),
    # 弦长
    "韦达定理求斜弦长度": F((1 + 2**2) * (4**2 + 4 * 5 * 5), 5**2),
    "已知弦中点，确定弦的方向与方程": 2**2 + 5**2,
    "圆内定点引弦，用线段乘积找另一段": 4 + F(10**2 - 6**2, 4),
    # 圆与圆的位置关系
    "变半径问题用严格三角形不等式": sum(range(abs(4 - 9) + 1, 4 + 9)),
    "公切线条数靠内外两类分别判断": 2 * int(5 > abs(6 - 2)) + 2 * int(5 > 6 + 2),
    "公切线切点间距离化成直角三角形": isqrt(17**2 - (3 + 5) ** 2),
    # 导数运算
    "分段点先验连续，再对齐左右变化率": 3 * 2**2 - 1 - 2 * (6 * 2),
    "给函数恒等式求导，用特殊点消去未知项": F(15, 2 + 3),
    # 切线方程
    "从截距读切线围成的三角形面积": F(6 * 6, 2),
    "切线与三次曲线再交，利用切点重根": -F(6, 2) - 2 * 1,
    # 导数与单调性
    "把含导数条件认成一个乘积的导数": -3,
    "看到自变量乘导数，尝试构造商": F(6 * 3**2, 3**2),
    "一次求导仍难判号，转而研究导函数": 2 * 1 - 2 * 0 - 2,
    # 导数与极值
    "极值点之差与极值差的三次关系": abs(
        (-3) * (-2) ** 3 - 3 * (-3) * 4 * (-2) - ((-3) * 2**3 - 3 * (-3) * 4 * 2)
    ),
    "复合函数的峰谷既看内层折返也看外层驻点": sum(m % 2 for m in (2, 1, 2)),
    "利用两个极值判断三次方程有几根": sum(
        (2**3 - 12 * 2) < m < ((-2) ** 3 - 12 * (-2)) for m in range(-20, 21)
    ),
    # 导数与最值
    "区间端点随参数移动，先比较端点与驻点": sum(t <= isqrt(16) <= t + 2 for t in range(1, 6)),
    "整数约束下先做连续优化，再比较相邻整数": min(range(1, 15), key=lambda n: 5 * n + F(103, n)),
    # 导数证明不等式
    "先证明一个更易比较的对数下界": F(2 * (12 - 5), 12 + 5),
    "多项式与指数比较，逐层证明导数非负": F(2**2, 2),
    "固定和的双变量问题改成中心对称的一元式": 2 * (6 // 2) ** 3,
    # 分类加法计数原理
    "按最后一步拆成互不重叠的走法": sum(comb(7 - 2 * k, k) for k in range(3)),
    "按交集大小分类，固定选入几个人": sum(comb(6, k) * comb(5, 5 - k) for k in (2, 3)),
    "按最高不同数位比较整数大小": sum(
        100 * a + 10 * b + c < 231 for a, b, c in permutations(range(5), 3) if a
    ),
    # 分步乘法计数原理
    "每步排除相邻颜色，先看图是不是树": 4 * 3**6,
    "各对象独立选去处，留意空盒是否允许": 4 ** (6 - 3 + 1),
    "分解质因数，每个指数独立选择": sum(720 % (d * d) == 0 for d in range(1, isqrt(720) + 1)),
    # 排列
    "有重复元素时先给副本贴标签再去重": comb(8, 4) * comb(4, 2),
    "圆桌排列先固定一人消去整体旋转": 2 * factorial(7 - 2),
    "固定相对先后，只除去受限成员的内部顺序": factorial(6) // factorial(3),
    # 组合
    "相同物品分给不同对象，用隔板表示分界": sum(sum(v) == 7 for v in product(range(8), repeat=4)),
    "给比赛配对，组内和组间都要去重": factorial(8) // (2**4 * factorial(4)),
    "按任意一类人数分类证明组合恒等式": sum(comb(5, k) * comb(4, 3 - k) for k in range(4)),
    # 二项式定理
    "去掉高次倍数，计算大整数除法的余数": pow(21, 17, 100),
    "比较相邻项绝对值找最大数值系数": max(comb(5, k) * 3**k for k in range(6)),
    # 二项展开式系数
    "先求导再赋值，得到带次数权重的系数和": sum(k * k * comb(6, k) for k in range(7)),
    "两个高次括号先合并，再抽取指定幂": sum(
        comb(7, 6 - j) * comb(6, j) * (-1) ** j for j in range(7)
    ),
    # 条件概率
    "由并集反推交集，再换条件分母": (F(2, 3) + F(3, 4) - F(5, 6)) / F(3, 4),
    "加上条件后重新检查事件是否独立": F(1, 3) ** 2 / (1 - F(2, 3) ** 2),
    "用未知条件概率判断是否来自同一总体": F(3, 8) * F(2, 3) / F(5, 8),
    # 全概率公式
    "总概率已知，反求来源占比": (F(2, 5) - F(1, 5)) / (F(4, 5) - F(1, 5)),
    "按上一个状态拆分，逐轮更新概率": F(3, 4) ** 2 + F(1, 4) * F(1, 2),
    # 离散型随机变量分布列
    "首次成功就停止，末次还要并入全部失败": (1 - F(1, 4)) ** 3,
    "先求累计概率，再取相邻差得到最大值分布": F(
        sum(max(t) == 4 for t in product(range(1, 7), repeat=3)), 6**3
    ),
    "从原变量映射到新变量，合并同值概率": sum(
        F(w, 8) for x, w in zip(range(-1, 4), (1, 2, 1, 1, 3), strict=True) if abs(x - 1) == 2
    ),
    # 数学期望
    "为每个对象记零或一，逐项求期望": sum(
        k * F(comb(5, k) * comb(15, 6 - k), comb(20, 6)) for k in range(6)
    ),
    "用尾概率求平均等待次数": sum(k * F(1, 2) ** k for k in range(1, 5)) + 5 * F(1, 2) ** 4,
    "两种方案先列期望，再求选择临界值": F(4 + 6, 18 + 6),
    # 正态分布
    "标准化到同一把尺子再比较": F(9332 - 1587, 10000),
    "由等尾区间反推出均值和标准差": F(38 - 14, 2 * 3) ** 2,
    "线性变换下均值、方差与概率方向": abs(-5) * isqrt(9),
    # 二项分布
    "由均值与方差反求试验次数和成功率": F(4, 1 - F(3, 4)),
    "以相邻概率之比找最可能的成功次数": max(
        range(13), key=lambda k: comb(12, k) * 2**k * 3 ** (12 - k)
    ),
    "独立分组共用成功率时合并试验": F(sum(comb(3, i) * comb(3, 2 - i) for i in range(3)), 2**6),
    # 列联表
    "从百分比和合计反求各组人数": next(
        (150 - x) * 4 // 10 for x in range(151) if 9 * x + 6 * (150 - x) == 1080
    ),
    "分层后再比较，避免总比例掩盖组别差异": (F(18, 20) + F(24, 60)) / 2,
    # 独立性检验
    "样本按比例放大，检验量随人数变化": F(360, 120) * F(5, 2),
    "把四格表改写成一个未知数，反求显著差异门槛": next(
        a for a in range(21, 41) if 4 * F((a - 20) ** 2, 20) > F(6635, 1000)
    ),
    "逐格检查期望频数能否使用近似检验": min(F(r * c, 150) for r in (45, 105) for c in (30, 120)),
    # 三视图
    "选读 · 从正侧轮廓求最多能摆几块": sum(min(r, c) for r in (4, 2) for c in (4, 3, 1)),
    "选读 · 由三视图辨认贯穿孔，用挖补法求体积": 2 * (2 // 2) ** 2 * 7,
    # 二元一次不等式组
    "选读 · 由顶点逆向写出三角形区域": 3 * F(6 - 2, 6),
    "选读 · 消去一个变量，判断有没有公共取值": sum(
        3 * x - 2 < x + 4 and 2 - x <= x + 4 for x in range(-10, 11)
    ),
    # 线性规划
    "选读 · 用非负倍数合并约束证明最优": max(
        3 * x + 2 * y for x, y in product(range(8), repeat=2) if x + y <= 7 and 2 * x + y <= 10
    ),
    "选读 · 指定顶点最优，反求目标函数系数": F(10, 5),
    # 绝对值不等式
    "选读 · 两边都是绝对值时平方作差": sum(abs(3 * x - 2) <= abs(x + 6) for x in range(-10, 11)),
    "选读 · 三个距离之和在中间点取最小值": min(
        sum(abs(x - t) for t in (-3, 2, 6, 10, 12)) for x in range(-3, 13)
    ),
    # 不等式恒成立
    "选读 · 自变量只出现一次，检查区间两端": F(-6, 4),
    "选读 · 二次项有参数，先排查退化情形": sum(12 - 4 * m >= 0 for m in range(13)),
    # 不等式证明
    "选读 · 用倒数和与正数和配对": 3 * F(1, 18 // 3),
    "选读 · 同向排序放大乘积和": min(
        sum(a * b for a, b in zip((1, 4, 6), w, strict=True)) for w in permutations((2, 3, 9))
    ),
    # 函数周期性
    "选读 · 两条对称轴合成一个周期": 2 * (3 - (-2)),
    "选读 · 奇偶性与偏移对称轴共同确定函数值": (-7) * (-1) ** ((44 - 2) // 6),
    # 平面几何
    "选读 · 角平分线分边比来自面积比": F(15 * 12, 8 + 12),
    "选读 · 共圆四点用同弧圆周角和对角互补": 180 - 113 - 25,
    # 勾股定理
    "选读 · 斜边上的高把直角三角形分成两个相似三角形": 4**2 + 4 * 9,
    "选读 · 展开相邻面，求盒子表面最短路线": isqrt(
        min((a + b) ** 2 + c * c for a, b, c in permutations((3, 5, 15)))
    ),
    # 多项式系数
    "选读 · 通过根与系数的关系读出对称和": sum(a * b for a, b in combinations((1, -2, 4, 5), 2)),
    "选读 · 三项式高次幂按次数分配": sum(sum(t) == 4 for t in product(range(3), repeat=4)),
    # 赋值法
    "选读 · 把展开中心移到题目需要的位置": (1 - 2) ** 4 + 3 * (1 - 2),
    "选读 · 在已知根处代入，消去未知商式": (2**4 + 2**2 + 2) - (1**4 + 1**2 + 2),
    # 构造与证明
    "选读 · 抽屉原理先造分类再给出边界反例": (4 - 1) * 7 + 1,
    "选读 · 用每次操作都不变的量排除目标": (6 * 8 // 2 - 1) - (6 * 8 // 2 - 3),
    # 整除性
    "选读 · 平方余数排除整数解": len({n * n % 8 for n in range(8)}),
    "选读 · 幂的循环末位，用整周期化简指数": pow(23, 2028, 10),
}


def test_supplement_covers_each_elective_and_review_topic():
    assert set(GUIDES) == set(BASE)
    assert len(GUIDES) == 48
    methods = [g for variants in GUIDES.values() for g in variants]
    assert len(methods) == len(_EXPECTED)
    assert {g.title for g in methods} == set(_EXPECTED)
    assert len({g.check.prompt for g in methods}) == len(methods)
    for topic, additions in GUIDES.items():
        assert len(additions) >= 2, topic
        combined = (*BASE[topic], *additions)
        assert len({g.title for g in combined}) == len(combined) >= 3, topic
        assert len({g.problem for g in combined}) == len(combined), topic
        assert len({g.check.prompt for g in combined}) == len(combined), topic


@pytest.mark.parametrize(
    "guide",
    [g for variants in GUIDES.values() for g in variants],
    ids=lambda g: g.title,
)
def test_independent_elective_result(guide: Guide):
    assert len(guide.aliases) >= 2
    assert len(guide.steps) >= 3 and len(guide.formulas) >= 2
    assert guide.check.why and guide.cue and guide.trap
    assert guide.check.prompt != guide.problem
    assert F(guide.check.answer) == _EXPECTED[guide.title]
