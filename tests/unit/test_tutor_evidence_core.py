"""Exercise the explicit work recognizers without depending on the public registry merge."""

import re

import pytest

from deeptutor.services.practice import tutor_coach as coach
from deeptutor.services.practice import tutor_step_evidence as evidence
from deeptutor.services.practice.tutor_evidence_core import MISTAKES
from deeptutor.services.practice.tutor_mandatory_drills import mandatory_drills

QUESTIONS = {item["id"]: {**item, "source": "drill"} for item in mandatory_drills()}

# The three columns are a false line, a sound step and a nearby statement
# that either describes another quantity or lacks enough evidence.
CASES = {
    # 集合与常用逻辑用语
    -201: ("A∩B＝{1，2，5，7，8，11}", "A∩B={5,8}", "A∪B={1,2,5,7,8,11}"),
    -202: ("不同日期数=3+3=6", "不同日期数=3+3-1=5", "两张表的记录条数=3+3=6"),
    -203: ("A在U中的补集=U∩A", "A在U中的补集=U\\A", "A=U∩A"),
    -204: ("含0的真子集个数＝2³＝8", "含0的真子集个数=2^3-1=7", "含0的子集个数=2^3=8"),
    -205: ("（−1）²＝−1", "(-1)^2=1", "-1^2=-1"),
    -206: ("两项都报的人数=18＋16＝34", "重复报名人数=18+16-27", "报名人次=18+16=34"),
    -207: ("12的倍数集=6的倍数集", "12的倍数集⊆6的倍数集", "12的倍数集≠6的倍数集"),
    -208: ("(-3)²=-9", "(-3)^2=9", "-3^2=-9"),
    -209: ("f(x)≤4的否定=f(x)≥4", "f(x)≤4的否定=f(x)>4", "f(x)<4的否定=f(x)≥4"),
    # 一元二次函数、方程和不等式
    -210: ("(x+2)(x−4)=x²+2x−8", "(x+2)(x-4)=x^2-2x-8", "(x-2)(x+4)=x^2+2x-8"),
    -211: ("(2−3a)−(2−3b)=3(a−b)", "(2-3a)-(2-3b)=3(b-a)", "(2-3b)-(2-3a)=3(a-b)"),
    # 函数的概念与性质
    -212: ("f(7)＝7²＋3＝52", "f(7)=4^2+3=19", "f(13)=7^2+3=52"),
    -213: ("f（2）=2²=4", "f(2)=3×2-1=5", "f(-2)=(-2)^2=4"),
    -214: ("f(-2)=f(0)=f(3)", "f(-2)>f(0)>f(3)", "f(-2)≠f(0)"),
    -215: ("f(−4)=f(4)=7", "f(-4)=-f(4)=-7", "|f(-4)|=f(4)"),
    -216: ("9−(4−6)²=9+4=13", "9-(4-6)^2=9-4=5", "9-(-(4-6)^2)=9+4"),
    -217: ("(1−3)(5−3)=4", "(1-3)(5-3)=-4", "|(1-3)(5-3)|=4"),
    -218: ("f(7)=-f(-3)=-8", "f(7)=f(-3)=8", "-f(7)=-f(-3)"),
    -219: ("f(g(1))=f(1)×g(1)=0", "f(g(1))=f(5)=24", "f(1)×g(1)=0"),
    -220: ("f(−6)=f(6)=10", "f(-6)=-f(6)=-10", "f(6)=2f(3)=10"),
    -221: ("x²-8x+k=(x−4)²+k", "x^2-8x+k=(x-4)^2+k-16", "x^2-8x+16+k=(x-4)^2+k"),
    # 指数函数与对数函数
    -222: ("3^(-1)=−3", "3^(-1)=1/3", "3×(-1)=-3"),
    -223: (
        "log₂(12)+log₂(6)−log₂(9)=log₂(12+6−9)",
        "log₂(12)+log₂(6)-log₂(9)=log₂(12×6/9)",
        "log₂(12+6-9)=log₂(9)",
    ),
    -224: ("a^(-2)=a²=9", "a^(-2)=1/a^2=9", "a^2=1/9"),
    -225: ("log₃(0)=0", "log₃(1)=0", "10−x²=0"),
    -226: ("|2x−5|−3=0⇔|2x−5|=−3", "|2x-5|-3=0⇔|2x-5|=3", "|2x-5|=3"),
    -227: (
        "第三次过滤后质量=125×(4/5)×3=300克",
        "第三次过滤后质量=125×(4/5)^3=64克",
        "125×(4/5)×3=300",
    ),
    # 三角函数
    -228: ("sin30°=√3/2", "sin30°=1/2", "sin60°=√3/2"),
    -229: ("cosα=√(1−(4/5)²)=3/5", "cosα=-√(1-16/25)=-3/5", "|cosα|=√(1-16/25)=3/5"),
    -230: ("sin210°=sin30°=1/2", "sin210°=-sin30°=-1/2", "|sin210°|=sin30°"),
    -231: (
        "cos75°cos15°＋sin75°sin15°=cos(75°＋15°)=0",
        "cos75°cos15°+sin75°sin15°=cos60°",
        "cos75°cos15°-sin75°sin15°=cos90°=0",
    ),
    -232: ("sin(2α)=2tanα/(1−tan²α)=24/7", "sin2α=2tanα/(1+tan²α)", "tan2α=2tanα/(1-tan²α)"),
    -233: ("(sinα+cosα)²=sin²α+cos²α=1", "(sinα+cosα)^2=sin^2α+2sinαcosα+cos^2α", "sin²α+cos²α=1"),
    -234: ("sin(3π/2)=1", "sin(3π/2)=-1", "cos(3π/2)=0"),
    -235: ("最小正周期=2π/3", "T=2π/4", "3×(2π/3)=2π"),
    -236: ("sin(π/2)=sin(3π/2)=1", "sin(π/2)=-sin(3π/2)", "|sin(π/2)|=|sin(3π/2)|"),
    -237: ("振幅=3+4=7", "振幅=√(3²+4²)=5", "3+4=7"),
    -238: ("2(x+π/3)=2x+π/3", "2(x+π/6)=2x+π/3", "2x+π/3=2(x+π/6)"),
    -239: ("tan45°=−1", "tan135°=-1", "tan(-45°)=-1"),
    # 平面向量及其应用
    -240: ("2a＝（4，−1）", "2a=(4,-2)", "a=(2,-1)"),
    -241: ("n−2=3", "n-2=-3", "n−2=−3，n=−1"),
    -242: ("B=(-2-7,5+8)", "B=(-2+7,5-8)", "反向位移后的点=(-9,13)"),
    -243: ("a·b=(-3)×2+4×5=14", "a·b=(-3)×5+4×2=-7", "(-3)×2+4×5=14"),
    -244: ("2k＋3×4＝0", "2k-3×4=0", "2k+(-3)×4=0"),
    -245: ("cosθ=-6/(3+4)=-6/7", "cosθ=-6/(3×4)=-1/2", "-6/(3+4)=-6/7"),
    -246: ("位移向量的模=5＋12=17", "位移向量的模=√(5²+12²)", "沿网格走的距离=5+12"),
    -247: ("a·b=2＋4=6", "a·b=2-4=-2", "|2|+|-4|=2+4=6"),
    -248: ("BC=18×sin90°/sin30°=36", "BC=18×sin30°/sin90°", "18×sin90°/sin30°=36"),
    -249: ("两人直线距离²=5²+8²=89", "两人直线距离²=5²+8²−2×5×8×cos60°", "d²=5²+8²=89"),
    -250: ("花圃面积=7×12×sin150°=42", "花圃面积=7×12×sin150°/2", "平行四边形面积=7×12×sin150°"),
    -251: ("cos(A+B)=cosC=2/5", "cos(A+B)=-cosC", "sin(A+B)=sinC"),
    # 复数
    -252: ("Im(z)=z-5=-7i", "Im(z)=-7", "z-5=-7i"),
    -253: ("2y＋1＝5", "2y+1=-5", "|2y+1|=5"),
    -254: ("(2−i)(2＋i)=4−1=3", "(2-i)(2+i)=4-i²=5", "(2-1)(2+1)=4-1=3"),
    -255: ("(-2+5i)的共轭复数=-(-2+5i)=2-5i", "(-2+5i)的共轭复数=-2-5i", "-(-2+5i)=2-5i"),
    -256: ("z₁−z₂=2−3i−6＋3i=−4", "z₁-z₂=2-3i+6-3i", "z₁+z₂=2-3i-6+3i=-4"),
    # 立体几何初步
    -257: ("总棱数=6+6=12", "总棱数=6+6+6=18", "底棱总数=6+6=12"),
    -258: ("表面积=8×5+8×3+5×3=79", "表面积=2×(8×5+8×3+5×3)", "三个面面积之和=8×5+8×3+5×3=79"),
    -259: ("四棱锥体积=6²×10=360", "四棱锥体积=6²×10/3=120", "同底同高柱体体积=6²×10=360"),
    -260: ("AB与CD的夹角=90°", "AB与CD的夹角=0°", "AB与BC的夹角=90°"),
    -261: (
        "直线AB与平面ABCD的公共点个数=0",
        "直线AB与平面ABCD的公共点个数=无穷多",
        "直线A₁B₁与平面ABCD的公共点个数=0",
    ),
    -262: (
        "过垂足O与PQ平行的直线条数=0",
        "过垂足O与PQ平行的直线条数=1",
        "过垂足O与PQ垂直的空间直线条数=无数",
    ),
    -263: ("与底面垂直的面数=6-1=5", "与底面垂直的面数=6-2=4", "除底面外的面数=6-1=5"),
    -264: ("外接球半径=√(3²+4²+12²)=13", "球半径=√(3²+4²+12²)/2", "球的直径=√(3²+4²+12²)=13"),
    # 统计
    -265: (
        "平均用时=(12+17)÷2=14.5分钟",
        "平均用时=(8×12+12×17)/20",
        "两个组均值的算术平均数=(12+17)/2",
    ),
    -266: ("中位数=(3＋8)/2=5.5", "中位数=(6+8)/2", "记录中的第三项和第四项的平均数=(3+8)/2"),
    -267: ("标准差=36÷4=9", "标准差=√(36/4)", "方差=36/4=9"),
    -268: ("极差=8−4=4", "极差=8-(-4)=12", "8-4=4"),
    -269: ("该组人数=200×0.032=6.4", "该组人数=200×0.032×10=64", "200×0.032=6.4"),
    -270: ("第60百分位数=10×60%=6", "第60百分位数=(11+15)/2", "位置数=10×60%=6"),
    # 概率
    -271: ("有序结果总数=6+6=12", "有序结果总数=6×6=36", "最大点数之和=6+6=12"),
    -272: ("不合格频率=9/(240-9)", "不合格频率=9/240", "不合格数与合格数之比=9/(240-9)"),
    -273: ("样本空间元素个数=2+2+2=6", "样本空间元素个数=2×2×2=8", "2+2+2=6"),
    -274: (
        "恰好一盏灯亮的概率=1/3+3/4=13/12",
        "恰好一盏灯亮的概率=1/3×1/4+2/3×3/4",
        "点亮盏数的期望=1/3+3/4",
    ),
    # 函数单调性进阶
    -275: ("x²-6x+8=(x−3)²+8", "x²-6x+8=(x-3)²-1", "x²-6x+17=(x-3)²+8"),
    -276: ("左段最大值=2+k", "左段上界=2+k", "f(1)=2×1+k"),
}


@pytest.fixture(autouse=True)
def use_only_authored_rules(monkeypatch):
    # Drive the real normalization and answer splitter before and after the merge.
    monkeypatch.setattr(evidence, "_MISTAKES", MISTAKES)


def test_patterns_are_question_specific():
    assert set(MISTAKES) == set(CASES) <= set(QUESTIONS)
    for qid, (pattern, feedback) in MISTAKES.items():
        assert feedback.strip() and "=" in pattern
        for candidate in (
            "",
            "A",
            "B",
            "C",
            "D",
            "-7",
            "12",
            "1/3",
            "0.032",
            QUESTIONS[qid]["answer"],
        ):
            assert re.fullmatch(pattern, candidate) is None, (qid, candidate)
        pending = coach._pending("待补充", "")
        for other, (line, _, _) in CASES.items():
            if qid != other:
                assert evidence.refine(QUESTIONS[qid], line, pending) == pending, (qid, other)


@pytest.mark.parametrize(
    ("qid", "answer_only"),
    [
        (-201, "{1,2,5,7,8,11}"),
        (-204, "含0的真子集个数=8"),
        (-212, "f(7)=52"),
        (-219, "f(g(1))=0"),
        (-229, "cosα=3/5"),
        (-237, "最大值=9"),
        (-242, "B=(-9,13)"),
        (-249, "d²=89"),
        (-252, "虚部=-7i"),
        (-252, "Im(z)=-7i"),
        (-255, "(-2+5i)的共轭复数=2-5i"),
        (-267, "标准差=9"),
        (-271, "概率=5/36"),
        (-274, "(1/3)×(3/4)=1/4"),
        (-274, "两盏灯都亮的概率=(1/3)×(3/4)=1/4"),
        (-276, "k=4"),
    ],
)
def test_result_without_the_diagnostic_operation_is_insufficient(qid, answer_only):
    pending = coach._pending("待补充", "")
    assert evidence.refine(QUESTIONS[qid], answer_only, pending) == pending


@pytest.mark.parametrize("qid", CASES)
def test_only_an_explicit_wrong_step_supplies_evidence(qid):
    question = QUESTIONS[qid]
    wrong, correct, near = CASES[qid]
    pending = coach._pending("请补充过程", "")
    line = f" {wrong}。 "
    found = evidence.refine(question, line, pending)
    topic = question["tags"][0]
    assert found["verdict"] == "incorrect" and found["source"] == "verified", (qid, wrong)
    assert found["evidence"] == {topic: 0.0}
    assert found["missed_step"] == {
        "topic": topic,
        "source": "text",
        "quote": coach._answer_parts(line)[0][0],
    }
    assert found["feedback"] == MISTAKES[qid][1]

    # Full-line assertions only. Never turn a negation, quotation, correction,
    # alternative attempt, OCR-only final answer or a question into evidence.
    for text in (
        correct,
        near,
        re.split(r"[=＝]", wrong)[-1],
        question["answer"],
        f"答案：{wrong}",
        f"最终答案：{question['answer']}",
        f"不是{wrong}",
        f"{wrong}吗？",
        f"{wrong}？",
        f"“{wrong}”",
        f"{wrong}不成立",
        f"{wrong}，应改成{correct}",
        f"{wrong}\n{correct}",
        f"{correct}\n{wrong}",
        f"{wrong}\n{correct}\n答案：{question['answer']}",
        f"{wrong}=0=1",
        wrong.replace("=", "≠").replace("＝", "≠"),
    ):
        assert evidence.refine(question, text, pending) == pending, (qid, text)


@pytest.mark.parametrize("qid", CASES)
def test_conflicting_final_answer_abstains_and_other_sources_are_untouched(qid):
    question = QUESTIONS[qid]
    wrong, correct, _ = CASES[qid]
    key = question["answer"]
    graded = coach._verified(question, key)
    assert graded and graded["verdict"] == "correct"
    conflict = evidence.refine(question, f"{wrong}\n答案：{key}", graded)
    assert conflict["verdict"] == "ungraded" and conflict["evidence"] == {}
    assert "missed_step" not in conflict
    assert evidence.refine(question, f"{correct}\n答案：{key}", graded) == graded
    model = {**graded, "source": "model"}
    assert evidence.refine(question, wrong, model) == model
    pending = coach._pending("请补充过程", "")
    assert evidence.refine({**question, "source": "paper"}, wrong, pending) == pending


@pytest.mark.parametrize(
    ("qid", "line"),
    [
        (-204, "含 0 的真子集数 = 2^3"),
        (-213, "f(2)＝2^2"),
        (-219, "f(g(1))=g(f(1))=3"),
        (-220, "f(-6)=2f(3)=10"),
        (-229, "cosα=+√(1-16/25)"),
        (-229, "cosα=√(1-sin²α)"),
        (-235, "T=2π÷振幅"),
        (-237, "最大值=3+4+2=9"),
        (-243, "a⋅b = -3 * 2 + 4 * 5"),
        (-254, "(2-i)·(2+i)=2²-1"),
        (-259, "锥体体积=36*10"),
        (-272, "不合格率=240÷9"),
        (-274, "P(恰好一盏灯亮)=(1/3)×(3/4)=1/4"),
    ],
)
def test_equivalent_typography_and_other_explicit_forms(qid, line):
    pending = coach._pending("还需过程", "")
    result = evidence.refine(QUESTIONS[qid], line, pending)
    assert result["missed_step"]["topic"] == QUESTIONS[qid]["tags"][0]
