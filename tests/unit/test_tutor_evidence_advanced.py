"""A single explicit wrong step is evidence. A guess or partial calculation is not."""

import re

import pytest

from deeptutor.services.practice import tutor_step_evidence
from deeptutor.services.practice.tutor_coach import _pending, _verified
from deeptutor.services.practice.tutor_drills import drills
from deeptutor.services.practice.tutor_evidence_advanced import MISTAKES
from deeptutor.services.practice.tutor_repairs_advanced import REPAIRS
from deeptutor.services.practice.tutor_review_drills import review_drills

# Normalized wrong step, alternative notation, correct step, then a potentially
# misleading near-match (often a valid intermediate step with another label).
_CASES = {
    -13: ("f'(x)=3x-12", "f′(x)＝3x−12", "f'(x)=3x^2-12", "f'(0)=3×0-12"),
    -14: ("f'(x)=3x^2+mx", "f′(x)＝3x²＋mx", "f'(x)=3x^2+m", "f(x)=x^3+mx"),
    -15: (
        "f'(1)=(1+3)(1-1)^2(1-5)=-16",
        "f′(1)＝(1＋3)(1−1)²(1−5)＝−16",
        "f'(1)=(1+3)(1-1)^2(1-5)=0",
        "f'(1)=0",
    ),
    -16: ("y'=2x-2x", "y′＝2x−2x", "y'=2x-2", "y=2x-2x"),
    -17: ("y'=3x^2+x", "y′＝3x²＋x", "y'=3x^2+1", "y=x^3+x"),
    -18: ("切线方程y=2tx+t^2", "切线：y＝2tx＋t²", "切线方程y=2tx-t^2", "y=2tx+t^2"),
    -19: ("(u,v,1)·(0,1,3)=v-3", "(u，v，1)⋅(0，1，3)＝v−3＝0", "(u,v,1)·(0,1,3)=v+3=0", "v-3=0"),
    -20: (
        "两异面直线所成角的余弦=-1/(√2×√2)",
        "cos(两条直线所成角)＝(−1)/(√2*√2)＝−1/2",
        "两直线所成角的余弦=|-1|/2",
        "两方向向量夹角的余弦=-1/(√2×√2)",
    ),
    -21: (
        "方向向量在法线上投影的长度=4/√(3^2+4^2)",
        "法线方向的投影长度＝4/√(3²＋4²)＝4/5",
        "法线方向的投影长度=4/1",
        "线面角的正弦=4/√(3²+4²)",
    ),
    -22: ("cos∠AOB=|-1|/2", "cosAOB＝|−1|/2＝1/2", "cos∠AOB=-1/2", "|cos∠AOB|=|-1|/2"),
    -23: (
        "AP=(4-1,2-1,3-0)",
        "向量AP＝(4−1，2−1，3−0)＝(3，1，3)",
        "AP=(4-1,2-(-1),3-0)",
        "PA=(-3,-3,-3)",
    ),
    -24: ("Δx=-2-2", "横坐标变化量＝−2−2＝−4", "Δx=-2-(-2)=0", "Δy=-1-5"),
    -25: ("k=(1-7)/(5-3)", "斜率＝(1−7)/(5−3)＝−3", "k=(1-7)/(5-(-3))", "k=-3"),
    -26: ("x-y=2化为y=-x+2", "直线x−y＝2的斜率＝−1/1＝−1", "第一条直线的斜率=1", "k=-1/1"),
    -27: (
        "d=|5×2-12×6+9|/13",
        "最短距离＝|5*2−12*6＋9|/13＝53/13",
        "d=|5×2-12×(-6)+9|/13",
        "d=53/13",
    ),
    -28: (
        "PQ^2=(7-5)^2+(-3-2)^2",
        "|PQ|²＝(7−5)²＋(−3−2)²＝29",
        "PQ^2=(7-(-5))^2+(-3-2)^2",
        "PQ=√29",
    ),
    -29: ("r^2=11+6^2+8^2", "半径平方＝11＋6²＋8²＝111", "r^2=11+3^2+4^2", "r=111"),
    -30: (
        "d=|4×2+3×1-20|/5",
        "圆心到直线的距离＝|4*2＋3*1−20|/5＝9/5",
        "d=|4×2+3×(-1)-20|/5",
        "d=9/5",
    ),
    -31: (
        "切线斜率=(6-2)/(4-1)",
        "切线的斜率＝(6−2)/(4−1)＝4/3",
        "半径斜率=(6-2)/(4-1)=4/3",
        "k=(6-2)/(4-1)",
    ),
    -32: (
        "半弦长=2√(169-5^2)",
        "弦的中点到端点的距离＝2×√(169−5²)＝24",
        "半弦长=√(169-5²)=12",
        "弦长=2√(169-5²)",
    ),
    -33: ("圆心距=3+4", "两圆心的距离＝3＋4＝7", "圆心距=√(3²+4²)", "半径和=7+2"),
    -34: ("c^2=169+25", "半焦距的平方＝169＋25＝194", "c²=169-25=144", "a²=c²+25"),
    -35: ("b^2=10^2+6^2", "虚半轴平方＝10²＋6²＝136", "b²=10²-6²=64", "b²=64"),
    -36: ("|PF1|+|PF2|=2a", "|PF₁|＋|PF₂|＝2×a＝8", "|PF₁|-|PF₂|=2a=8", "|PF₁|+|PF₂|=20"),
    -37: (
        "渐近线y=kx的k^2=16/49",
        "渐近线斜率的平方＝16/49",
        "渐近线斜率的平方=49/16",
        "k^2=16/49",
    ),
    -38: ("焦点横坐标=12/2", "焦点的横坐标＝12/2＝6", "焦点横坐标=12/4=3", "p=12/2=6"),
    -39: ("准线方程y=-5", "准线：y＝−5", "准线方程y=5", "y=-5"),
    -40: ("y1+y2=-6/1", "两根之和＝−6/1＝−6", "y1+y2=-(-6)/1=6", "一次项系数=-6"),
    -41: (
        "(x-2)^2+y^2=(x-4)^2+(y-2)^2",
        "(x−2)²＋y²＝(x−4)²＋(y−2)²",
        "(x+2)²+y²=(x-4)²+(y-2)²",
        "(x-4)²+(y-2)²=(x+2)²+y²",
    ),
    -42: ("4x+4y的最大值=4×3+4×4", "max(4x＋4y)＝4*3＋4*4＝28", "上界=4×3+4×4=28", "4x+4y≤4×3+4×4"),
    -43: ("(n+1)^2-n^2=2n-1", "(n＋1)²−n²＝2n−1", "(n+1)²-n²=2n+1", "n²-(n-1)²=2n-1"),
    -44: ("a1=S1-S0=6-4", "a₁＝S₁−S₀＝6−4＝2", "a1=S1-S0=6-0=6", "a1=S1-S0"),
    -45: ("2(an-c)=2an-c", "2aₙ−1−c＝2×(aₙ−c)＝2aₙ−c", "2(an-c)=2an-2c", "2an-1-c=2(an-c)"),
    -46: ("S8=1/2-1/9", "前8项和＝1/2−1/9＝7/18", "S8=1/2-1/10", "S7=1/2-1/9"),
    -47: ("a4=2×4-3×4", "a₄＝2*4−3*4＝−4", "a₄=2⁴-3×4=4", "a4=-4"),
    -48: ("S16=8(2-1)", "前16项和＝8·(2−1)＝8", "S16=8(1-2)=-8", "前16项和的绝对值=8(2-1)"),
    -49: ("f'(x)=4(3x-1)^3", "f′(1)＝4×2³＝32", "f′(x)=12(3x-1)³", "f′(1)=4×2³×3"),
    -50: ("f'(x)=3x^2-6x+9", "f′(x)＝3x²−6x＋9", "f′(x)=3x²-12x+9", "f(1)=1-6+9+2"),
    -51: ("f(-1)=(-1)^3-3+2", "f(−1)＝(−1)³−3＋2＝−2", "f(-1)=(-1)³-3×(-1)+2=4", "f(1)=1³-3+2"),
    -52: ("(2x-lnx)'=2+1/x", "(2x−ln x)′＝2＋1/x", "(2x-ln x)′=2-1/x", "h'(x)=2+1/x"),
    -53: ("报名方案数=3×4×2", "总选法数＝3*4*2＝24", "报名方案数=3+4+2", "3×4×2=24"),
    -54: ("徽章种数=3+4+2", "总搭配数＝3＋4＋2＝9", "徽章种数=3×4×2", "3+4+2=9"),
    -55: ("排法数=6×6×6", "总排法数＝6*6*6＝216", "排法数=6×5×4", "6×6×6=216"),
    -56: ("不同小组数=8×7", "无序选法数＝8·7＝56", "有序选法数=8×7=56", "无序选法数=8×7/2"),
    -57: ("T3=C6^3×2^3x^3", "第3项＝C(6，3)·2³×x³＝160x³", "T3=C6^2×2²x⁴", "T4=C6^3×2³x³"),
    -58: ("x^2系数=C5^2×2^2", "x²的系数＝C(5，2)·2²＝40", "x²系数=C5^2×2²×(-1)³", "C5^2×2²=40"),
    -59: (
        "条件概率=3/36",
        "P(第一次点数为偶数|和为8)＝3/36＝1/12",
        "条件概率=3/5",
        "P(和为8且第一次为偶数)=3/36",
    ),
    -60: (
        "总合格率=(9/10+4/5)/2",
        "P(合格)＝(9/10＋4/5)/2＝17/20",
        "总合格率=(2/5)×(9/10)+(3/5)×(4/5)",
        "(9/10+4/5)/2=17/20",
    ),
    -61: ("p+2p=1+1/4", "p＋2p＝1＋1/4＝5/4", "p+2p=1-1/4", "p+2p+1/4=1"),
    -62: (
        "净得分期望=6×1/4+2×1/2+4×1/4",
        "净得分的数学期望＝6*(1/4)＋2*(1/2)＋4*(1/4)＝7/2",
        "净得分期望=6×1/4+2×1/2-4×1/4",
        "E(X)=6×1/4+2×1/2+4×1/4",
    ),
    -63: ("P(X>15)=P(X>9)", "P(X＞9)＝P(X＞15)", "P(X>15)=P(X<9)", "P(X>9)=p"),
    -64: (
        "P(对对错)=3×(2/3)^2×(1/3)",
        "依次对、对、错的概率＝3*(2/3)²*(1/3)＝4/9",
        "P(对对错)=(2/3)²×(1/3)",
        "P(恰好答对2题)=3×(2/3)²×(1/3)",
    ),
    -65: (
        "乙组不支持人数=50-29",
        "乙组不支持的人数＝50−29＝21",
        "乙组不支持人数=50-(48-29)",
        "50-29=21",
    ),
    -66: ("5.20-6.635=1.435", "5.2−3.841＝−1.359", "5.20-6.635=-1.435", "|5.20-6.635|=1.435"),
    -401: (
        "高3的一摞可能位置数=1+1",
        "高度为3的一摞的位置数＝1＋1＝2",
        "高3的一摞可能位置数=1×1",
        "两图中高3的轮廓数=1+1",
    ),
    -402: (
        "y=1时x取值集合={1,2,3,4}",
        "y＝1时x的取值集合＝{1，2，3，4}",
        "y=1时x的取值集合={2,3,4}",
        "y=1时x∈{1,2,3,4}",
    ),
    -403: (
        "a(x+2y)+(2x+y)=(a+1)x+(2a+1)y",
        "a×(x＋2y)＋(2x＋y)＝(a＋1)x＋(2a＋1)y",
        "a(x+2y)+(2x+y)=(a+2)x+(2a+1)y",
        "(x+2y)+(2x+y)=3x+3y",
    ),
    -404: (
        "距离和=|x-1|-|x-5|",
        "两段距离的和＝|x−1|−|x−5|",
        "距离和=|x-1|+|x-5|",
        "距离差=|x-1|-|x-5|",
    ),
    -405: (
        "x^2-8x+18=(x-8)^2-46",
        "x²−8x＋18＝(x−8)²＋18",
        "x²-8x+18=(x-4)²+2",
        "(x-8)²=x²-16x+64",
    ),
    -406: (
        "(2a-3b)^2=4a^2-6ab+9b^2",
        "(2a−3b)²＝4a²−6a·b＋9b²",
        "(2a-3b)²=4a²-12ab+9b²",
        "2a×(-3b)=-6ab",
    ),
    -407: ("2027=337×6+3", "2027＝337*6＋3", "2027=337×6+5", "2027=338×6-1"),
    -408: ("SADE/SABC=AD/AB", "S△ADE/S△ABC＝AD/AB＝2/5", "SADE/SABC=(AD/AB)^2", "AD/AB=2/5"),
    -409: ("原高=√(2.5^2+0.7^2)", "梯顶原高＝√(2.5²＋0.7²)", "梯顶原高=√(2.5²-0.7²)", "原高=2.4"),
    -410: (
        "x²的系数=1×(-1)+1×3",
        "二次项系数＝1*(−1)＋1*3＝2",
        "x²的系数=1×(-1)+(-2)×1+1×3",
        "1×(-1)+1×3=2",
    ),
    -411: (
        "P(1)-P(-1)=1^4-(2-1)^4",
        "P(1)−P(−1)＝1⁴−(2−1)⁴＝0",
        "P(1)-P(-1)=1⁴-(2+1)⁴=-80",
        "P(1)-P(1)=1⁴-(2-1)⁴=0",
    ),
    -412: (
        "横纵坐标的奇偶组合={(奇,奇),(偶,偶)}",
        "格点的全部奇偶组合＝{(奇，奇)，(偶，偶)}",
        "横纵坐标的奇偶组合={(奇,奇),(奇,偶),(偶,奇),(偶,偶)}",
        "横纵坐标同奇偶的组合={(奇,奇),(偶,偶)}",
    ),
    -413: ("n^2-1=(n-1)^2", "n²−1＝(n−1)²", "n²-1=(n-1)(n+1)", "(n-1)²=n²-2n+1"),
}
_DRILLS = {row["id"]: dict(row, source="drill") for row in drills() + review_drills()}


@pytest.fixture
def recognize(monkeypatch):
    # Exercise the actual normalization and answer extraction without touching
    # the shared mapping or requiring the new rules to be registered globally.
    monkeypatch.setattr(tutor_step_evidence, "_MISTAKES", MISTAKES)
    return tutor_step_evidence.refine


def test_advanced_evidence_has_authored_drills_and_fixtures():
    assert set(MISTAKES) == set(_CASES)
    assert set(MISTAKES) <= set(REPAIRS) <= set(_DRILLS)
    for pattern, feedback in MISTAKES.values():
        assert re.compile(pattern).groups == 0
        assert len(feedback) > 12
        assert not any(word in feedback for word in ("一定是", "猜测", "答案是", "答案为"))


@pytest.mark.parametrize("qid", _CASES)
def test_typed_explicit_step_can_be_cited(qid, recognize):
    q = _DRILLS[qid]
    wrong, alternative, _, _ = _CASES[qid]
    waiting = _pending("等候检查", "")
    for line in (wrong, alternative, "  " + wrong.replace("=", " = ") + "。"):
        result = recognize(q, line, waiting)
        assert result["verdict"] == "incorrect"
        assert result["source"] == "verified"
        assert result["feedback"] == MISTAKES[qid][1]
        assert result["evidence"] == {q["tags"][0]: 0}
        assert result["missed_step"]["source"] == "text"
        assert result["missed_step"]["topic"] == q["tags"][0]
    assert recognize(q, wrong, waiting)["missed_step"]["quote"] == wrong


@pytest.mark.parametrize("qid", _CASES)
def test_bare_answer_correct_work_and_ambiguous_steps_are_not_cited(qid, recognize):
    q = _DRILLS[qid]
    wrong, _, right, near = _CASES[qid]
    waiting = _pending("等候检查", "")
    for text in (
        right,
        near,
        q["answer"],
        "答案：" + q["answer"],
        "A",
        "-2",
        "1/3",
        wrong.rsplit("=", 1)[-1],
        "答案：" + wrong,
        "不是" + wrong,
        wrong + "吗？",
        "假设" + wrong,
        "如果" + wrong,
        "“" + wrong + "”",
        wrong + "（已改）",
        wrong + "，改为" + right,
        wrong + "\n" + right,
        right + "\n" + wrong,
        wrong + "\n我不确定",
        wrong + "≠" + right,
        wrong + "+0",
    ):
        assert recognize(q, text, waiting) == waiting, (qid, text)
    # The arithmetic rule must never override the configured model or be
    # reused on a non-authored question that happens to have the same ID.
    model = dict(waiting, source="model")
    assert recognize(q, wrong, model) == model
    assert recognize(dict(q, source="paper"), wrong, waiting) == waiting


@pytest.mark.parametrize("qid", _CASES)
def test_correct_final_with_explicit_false_step_is_unscored(qid, recognize):
    q = _DRILLS[qid]
    verified = _verified(q, q["answer"])
    assert verified and verified["verdict"] == "correct"
    wrong = _CASES[qid][0]
    result = recognize(q, wrong + "\n答案：" + q["answer"], verified)
    assert result["verdict"] == "ungraded"
    assert result["evidence"] == {}
    assert "missed_step" not in result
