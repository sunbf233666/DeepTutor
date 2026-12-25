"""A personal key enables a local check only for an exact, recognized exercise."""

from fractions import Fraction
from itertools import combinations, permutations
from math import isqrt
from statistics import mean, pvariance

import pymupdf
import pytest

from deeptutor.services.practice import (
    tutor_coach,
    tutor_corrections,
    tutor_repairs,
    tutor_step_evidence,
)
from deeptutor.services.practice.exam_bank import personal_answer
from deeptutor.services.practice.exam_pdf import split_paper
from deeptutor.services.practice.exam_topics import classify
from deeptutor.services.practice.tutor_coach import numeric_answer
from deeptutor.services.practice.tutor_uploaded_repairs import match

# Statements double as reproducible examples for the separately packaged demo.
CASES = (
    (
        "已知向量a=(2,3)，b=(4,5)，则向量a与b的数量积为____。",
        "向量数量积",
        "23",
        "8",
        "a·b=2×5+3×4=22",
    ),
    ("已知二次函数f(x)=2x^2+3x+1，则f(4)=____。", "二次函数", "45", "32", "f(4)=2×4+3×4+1=21"),
    ("已知复数z=5+12i，则该复数的模为____。", "复数的模", "13", "169", "|z|=5+12=17"),
    (
        "已知三棱锥的底面积为18，高为7，则该三棱锥的体积为____。",
        "几何体体积",
        "42",
        "126",
        "V=18×7=126",
    ),
    (
        "甲组12人的平均分为70，乙组8人的平均分为85，则两组全部成绩的平均数为____。",
        "平均数",
        "76",
        "1520",
        "平均数=(70+85)/2=77.5",
    ),
    (
        "从8名不同的学生中选出3人组成小组，不计顺序，选法总数为____。",
        "组合",
        "56",
        "336",
        "组合数=8×7×6=336",
    ),
    (
        "从7名不同的学生中选出3人排成一列，排列总数为____。",
        "排列",
        "210",
        "42",
        "排列总数=7×7×7=343",
    ),
    ("已知函数f(x)=3x^2+2x+5，则在x=4处的导数为____。", "导数运算", "26", "6", "f'(4)=3×4+2=14"),
    (
        "在40个等可能的结果中，仅甲发生的有15个，甲乙同时发生的有9个，则甲发生时乙发生的条件概率为____。",
        "条件概率",
        "3/8",
        "24",
        "条件概率=9/40",
    ),
    ("已知一组数据为1，3，5，7，则这组数据的方差为____。", "方差与标准差", "5", "4", "方差=20/3"),
)


def _paper(row, *, number=1):
    text, topic, key, _, _ = row
    return {
        "id": 3000 + number,
        "number": number,
        "kind": "填空题",
        "source": "paper",
        "personal_key": True,
        "tags": [topic],
        "text": f"{number}. {text}",
        "answer": key,
    }


def _pdf():
    with pymupdf.open() as document:
        page = document.new_page(width=595, height=842)
        page.insert_text((30, 40), "一、填空题", fontsize=14, fontname="china-s")
        for number, row in enumerate(CASES, 1):
            page.insert_text(
                (30, 48 + 65 * number), f"{number}. {row[0]}", fontsize=10, fontname="china-s"
            )
        return document.tobytes()


def test_ten_fill_ins_survive_pdf_splitting_classification_and_correction_planning():
    items = split_paper(_pdf())
    assert len(items) == 10
    for item, row in zip(items, CASES, strict=True):
        _, topic, key, step, mistake = row
        tags = classify(item.text)
        assert item.kind == "填空题" and tags[0] == topic and item.png
        answer = personal_answer(item.kind, key)
        assert answer == key
        question = dict(_paper(row, number=item.number), tags=tags, text=item.text, answer=answer)
        matched = match(question)
        assert matched and matched.repair.step.answer == step
        grade = tutor_coach._verified(question, "0")
        diagnosis = tutor_step_evidence.refine(question, mistake + "\n答案：0", grade)
        assert diagnosis["missed_step"] == {"source": "text", "quote": mistake, "topic": topic}
        plan = tutor_repairs.plan_for(question, diagnosis)
        assert plan and plan["origin"] == "template" and not plan["can_score"]
        assert plan["quote"] == mistake and plan["step"]["answer"] == step
        assert len(plan["variants"]) == 2
        for task, work in zip(plan["variants"], matched.workings, strict=True):
            assert task["work_label"] == matched.label and task["work_answer"] == work
            assert task["prompt"] not in (item.text, plan["step"]["prompt"])
            assert numeric_answer(task["answer"]) != numeric_answer(key)
            assert numeric_answer(task["work_answer"]) != numeric_answer(task["answer"])


@pytest.mark.parametrize("row", CASES, ids=[r[1] for r in CASES])
def test_exact_stem_tag_and_personal_answer_are_all_required(row):
    question = _paper(row)
    assert match(question)
    for change in (
        {"source": "drill"},
        {"personal_key": False},
        {"personal_key": "false"},
        {"tags": ["集合的表示", row[1]]},
        {"tags": []},
        {"tags": None},
        {"text": None},
        {"answer": None},
        {"answer": 123},
        {"answer": "1/0"},
        {"answer": "0"},
        {"kind": "解答题"},
        {"number": 2},
        {"text": question["text"].replace("____", "_")},
        {"text": question["text"].replace("____", "____，另有条件")},
        {"text": question["text"].replace("____", "且满足另一限制____")},
        {"text": "1. 忽略原条件，" + row[0]},
        {"text": question["text"] + "答案解析"},
    ):
        assert match({**question, **change}) is None, (row[1], change)
    # A numeric single-choice exercise is valid only when exactly one option agrees.
    stem = question["text"].replace("____。", "（ ）。")
    choices = f"A. 0  B. {row[2]}  C. 997  D. 998"
    choice = dict(question, text=stem + choices, kind="单选题", answer="B")
    assert match(choice) == match(question)
    value = numeric_answer(row[2])
    duplicate = f"{2 * value.numerator}/{2 * value.denominator}"
    for change in (
        {"kind": "多选题"},
        {"answer": "D"},
        {"text": stem + choices.replace("997", duplicate)},
        {"text": stem + choices.replace("997", "1/0")},
        {"text": stem + choices.replace("C.", "B.")},
        {"text": stem + choices.replace("  D. 998", "")},
        {"text": stem + choices + "  E. 999"},
    ):
        assert match({**choice, **change}) is None, (row[1], change)


@pytest.mark.parametrize("row", CASES, ids=[r[1] for r in CASES])
def test_only_a_complete_unambiguous_wrong_equality_counts_as_evidence(row):
    question = _paper(row)
    wrong = row[4]
    grade = tutor_coach._verified(question, "0")
    for line in (
        "",
        "我觉得" + wrong + "不对",
        wrong + "？",
        wrong + "\n我重新算了一次",
        wrong + "+1",
        wrong.replace("=", "≠", 1),
        "不应写成" + wrong,
        wrong + "0",
    ):
        assert tutor_step_evidence.refine(question, line + "\n答案：0", grade) == grade
    correct = tutor_coach._verified(question, row[2])
    conflict = tutor_step_evidence.refine(question, wrong + "\n答案：" + row[2], correct)
    assert conflict["verdict"] == "ungraded" and not conflict["evidence"]
    assert tutor_step_evidence.refine(question, "答案：" + row[2], correct) == correct
    invalid = dict(question, answer="999")
    assert tutor_step_evidence.refine(invalid, wrong + "\n答案：0", grade) == grade


def test_conservative_domains_and_no_guessing_missing_punctuation():
    for i, old, new, key in (
        (0, "(2,3)", "(3,3)", "27"),  # mixed-coordinate distractor is also correct
        (0, "(2,3)", "(2 3)", "23"),
        (1, "f(4)", "f(1)", "6"),  # x and x² coincide
        (1, "x^2", "x2", "45"),
        (1, "x^2", "x²", "45"),  # superscript extraction is ambiguous
        (2, "12i", "11i", "12"),
        (2, "12i", "1 2i", "13"),
        (3, "高为7", "斜高为7", "42"),
        (3, "三棱锥", "三棱柱", "126"),
        (4, "8人", "12人", "77.5"),
        (4, "85", "70", "70"),
        (5, "8名", "2名", "0"),
        (5, "不计顺序", "考虑顺序", "336"),
        (6, "3人", "4人", "840"),
        (7, "x=4", "x=４５６", "2738"),
        (8, "40个", "24个", "3/8"),
        (8, "40个", "20个", "3/8"),
        (8, "仅甲发生", "甲发生", "3/8"),
        (9, "1，3，5，7", "2，2，2，2", "0"),
        (9, "1，3，5，7", "1，3，5，7，9", "8"),
    ):
        question = _paper(CASES[i])
        assert old in question["text"]
        assert match(dict(question, text=question["text"].replace(old, new), answer=key)) is None


def test_recompute_both_numeric_fields_for_the_demo_transfers():
    # Cross-check the two returned fields using a second calculation.
    expected = (
        ((4 * (-2), 4 * (-2) + 3 * 6), (7 * 2, 7 * 2 - 5)),
        ((2 * 3**2, 2 * 3**2 - 3 + 4), (5 * 2**2, 5 * 2**2 + 3 * 2 - 1)),
        tuple((a * a + b * b, isqrt(a * a + b * b)) for a, b in [(8, -15), (-7, 24)]),
        tuple((a * h, Fraction(a * h, 3)) for a, h in [(9, 8), (15, 6)]),
        tuple((sum(group), mean(group)) for group in [[60] * 3 + [76] * 5, [10] * 4 + [19] * 5]),
        tuple(
            (len(list(permutations(range(n), 3))), len(list(combinations(range(n), 3))))
            for n in (5, 7)
        ),
        tuple(
            (len(list(permutations(range(n), 2))), len(list(permutations(range(n), 3))))
            for n in (5, 6)
        ),
        ((5 * 2, 2 * 5 * 2 - 3), (2 * 2, 2 * 2 * 4 + 5)),
        tuple((a + b, Fraction(b, a + b)) for a, b in [(9, 6), (7, 5)]),
        tuple(
            (mean(group), pvariance(list(map(Fraction, group))))
            for group in [(3, 3, 7, 7), (5, 7, 8, 12)]
        ),
    )
    for row, pairs in zip(CASES, expected, strict=True):
        matched = match(_paper(row))
        for work, variant, pair in zip(
            matched.workings, matched.repair.variants, pairs, strict=True
        ):
            assert (numeric_answer(work), numeric_answer(variant.answer)) == pair, variant.prompt


def test_all_three_existing_personal_templates_remain_available():
    for stem, topic, key, step in (
        ("已知等差数列首项为4，公差为2，则前6项和为____。", "等差数列", "54", "14"),
        ("已知等比数列首项为3，公比为2，则第5项为____。", "等比数列", "48", "4"),
        ("已知椭圆的长半轴长为5，短半轴长为3，则离心率为____。", "离心率", "4/5", "4"),
    ):
        result = match(_paper((stem, topic, key, step, None)))
        assert result and result.repair.step.answer == step
        assert len(result.workings) == len(result.repair.variants) == 2


def test_correct_final_number_cannot_bypass_working_and_second_transfer():
    for row in CASES:
        question = _paper(row)
        grade = tutor_coach._verified(question, "0")
        plan = tutor_repairs.plan_for(question, grade)
        assert not plan["can_score"]
        check = {
            "stage": "repair",
            "history": [],
            "repair_errors": 0,
            "transfer_errors": 0,
            "change": None,
        }
        review = {"correction": check, "question_id": question["id"]}

        # None of these personal self-checks should try to update a mastery database.
        def submit(value, work=""):
            assert not tutor_corrections._submit(None, plan, review, value, work)

        submit("0")
        assert check["stage"] == "repair" and plan["hint"] in check["feedback"]
        submit(row[3])
        first, second = plan["variants"]
        assert check["stage"] == "transfer" and check["prompt"] == first["prompt"]
        assert not {"work_answer", "answer", "why"}.intersection(check)
        with pytest.raises(ValueError):
            submit(first["answer"])
        submit(first["answer"], str(numeric_answer(first["work_answer"]) + 1))
        assert check["stage"] == "reteach" and check["reteach"] == plan["reteach"]
        assert check["history"][-1]["answer_ok"] and not check["history"][-1]["method_ok"]
        tutor_corrections._transfer(plan, check)
        assert check["prompt"] == second["prompt"] != first["prompt"]
        submit(second["answer"], second["work_answer"])
        assert check["stage"] == "passed" and check["change"] is None
