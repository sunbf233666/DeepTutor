"""Exercise all correction keys and the gated, data-local state transitions."""

import json
import sqlite3
from uuid import uuid4

import pytest

from deeptutor.services.practice import tutor_bank as bank
from deeptutor.services.practice import tutor_coach as coach
from deeptutor.services.practice import tutor_corrections as flow
from deeptutor.services.practice import tutor_record as record
from deeptutor.services.practice import tutor_repairs as repairs
from deeptutor.services.practice import tutor_step_evidence
from deeptutor.services.practice.tutor_guides import public
from deeptutor.services.practice.tutor_method_drills import LINKS
from deeptutor.services.practice.tutor_repairs import WORKINGS


def _db():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(record._SCHEMA + record._MODEL_SCHEMA + record._CHECK_SCHEMA)
    return db


def _begin(db, q, grade):
    review = {k: grade[k] for k in ("verdict", "feedback", "steps", "next_hint", "source")}
    review.update(question_id=q["id"], changes=[], recommendation=None)
    row = db.execute(
        "INSERT INTO attempts(request_id,topic,question_id,title,solution,has_image,review) VALUES(?,?,?,?,?,?,?)",
        (str(uuid4()), q["tags"][0], q["id"], q["title"], "wrong", 0, record.encode(review)),
    )
    flow.begin(db, row.lastrowid, q, grade, review)
    return review


def _advance(db, q, check, value="", work="", action="submit", changed=True):
    review, advanced = flow.advance(
        db, [q], set(q["tags"]), check["id"], check["revision"], action, value, work
    )
    assert advanced is changed
    return review["correction"]


def _wrong(q):
    return {
        "verdict": "incorrect",
        "source": "verified",
        "feedback": "本次结果有误",
        "steps": ["先隐藏参考答案"],
        "next_hint": "先隐藏提示",
        "evidence": {q["tags"][0]: 0.0},
    }


def test_full_coverage_and_each_key_has_a_complete_path(tmp_path, monkeypatch):
    monkeypatch.setattr(bank.exam_bank, "bank_path", lambda: tmp_path / "absent")
    qs = {q["id"]: q for q in bank.questions()}
    assert qs.keys() == repairs.DRILLS.keys()
    assert set(repairs.CORE) | set(repairs.ADVANCED) <= set(tutor_step_evidence._MISTAKES)
    assert set(WORKINGS) == set(qs) | set(repairs.REVIEWED)
    assert repairs.REVIEWED.keys() == bank._REVIEWED.keys()
    for topic, links in LINKS.items():
        expected = {k for k in links.values()}
        assert {g["question_id"] for g in public(topic) if "question_id" in g} == expected
        assert all(topic in qs[qid]["tags"] for qid in expected)
    for i, (digest, (_answer, _, title)) in enumerate(bank._REVIEWED.items(), 1):
        qs[i] = {
            "id": i,
            "title": title,
            "source": "curated",
            "tags": ["已核验知识点"],
            "reviewed_hash": digest,
        }
    for q in qs.values():
        repair = repairs.DRILLS[q["id"]] if q["id"] < 0 else repairs.REVIEWED[q["reviewed_hash"]]
        assert len(repair.variants) >= 2
        assert len({v.prompt for v in (repair.step, *repair.variants)}) == 1 + len(repair.variants)
        assert repair.method and repair.hint and repair.reteach
        for v in (repair.step, *repair.variants):
            assert v.prompt and v.why and coach.numeric_answer(v.answer) is not None
        db = _db()
        try:
            review = _begin(db, q, _wrong(q))
            check = review["correction"]
            assert review["steps"] == [] and check["stage"] == "repair"
            assert "先隐藏" not in json.dumps(review, ensure_ascii=False)
            assert repair.variants[0].prompt not in json.dumps(review, ensure_ascii=False)
            assert repair.step.why not in json.dumps(review, ensure_ascii=False)
            sample = _advance(db, q, check, repair.step.answer)
            assert sample["stage"] == "transfer"
            assert sample["prompt"] == repair.variants[0].prompt
            assert record.progress(db) == {}
            assert sample["work_label"] and "work_answer" not in json.dumps(sample)
            work = WORKINGS[q.get("reviewed_hash", q["id"])][1][0]
            done = _advance(db, q, sample, repair.variants[0].answer, work)
            assert done["stage"] == "passed" and done["change"]["name"] == q["tags"][0]
            assert record.progress(db)[q["tags"][0]]["attempts"] == 1
            assert (
                json.loads(db.execute("SELECT review FROM attempts").fetchone()[0])["steps"] == []
            )
        finally:
            db.close()


def test_all_clinics_check_the_method_separately_before_giving_transfer_credit(tmp_path, monkeypatch):
    monkeypatch.setattr(bank.exam_bank, "bank_path", lambda: tmp_path / "absent")
    count = 0
    for q in bank.questions():
        db = _db()
        try:
            key = q["id"]
            repair = repairs.DRILLS[key]
            check = _begin(db, q, _wrong(q))["correction"]
            transfer = _advance(db, q, check, repair.step.answer)
            labels, answers = WORKINGS[key]
            for i, task in enumerate(repair.variants):
                label = labels if isinstance(labels, str) else labels[i]
                assert transfer["work_label"] == label and "work_answer" not in transfer
                assert transfer["prompt"] == task.prompt
                with pytest.raises(ValueError):
                    _advance(db, q, transfer, task.answer, "")
                if i == 0:
                    outcome = _advance(
                        db, q, transfer, task.answer, str(coach.numeric_answer(answers[i]) + 1)
                    )
                    assert "结果对了，但关键一步" in outcome["feedback"]
                    assert outcome["reteach"] == repair.reteach
                else:
                    outcome = _advance(
                        db, q, transfer, str(coach.numeric_answer(task.answer) + 1), answers[i]
                    )
                    assert "关键一步对了" in outcome["feedback"]
                    assert "关键步骤已经正确" in outcome["reteach"]
                assert "应填 " + answers[i] + "。" in outcome["feedback"]
                assert record.progress(db) == {}
                count += 1
                if i + 1 < len(repair.variants):
                    assert outcome["stage"] == "reteach"
                    transfer = _advance(db, q, outcome, action="next")
                else:
                    assert outcome["stage"] == "review"
        finally:
            db.close()
    assert count == sum(len(plan.variants) for plan in repairs.DRILLS.values())


def test_new_drill_answers_recalculated(tmp_path, monkeypatch):
    from fractions import Fraction
    from math import isqrt

    monkeypatch.setattr(bank.exam_bank, "bank_path", lambda: tmp_path / "absent")
    drills = {q["id"]: q for q in bank.questions()}
    expected = {
        -501: sum(k * 2**k for k in range(1, 6)),
        -502: sum(k * 3 ** (k - 1) for k in range(1, 5)),
        -503: len(range(2, 15)) * 8 // 2,
        -504: isqrt(25) - 1,
        -505: Fraction(isqrt(12**2 + 5**2), 12),
        -506: Fraction(2 - 2 * Fraction(-1, 2), 4),
        -507: Fraction(-2 * 9, 25),
        -508: sum(abs(3 * k - 11) for k in range(1, 8)),
    }
    for id, value in expected.items():
        assert coach.numeric_answer(drills[id]["answer"]) == value


def test_clear_wrong_step_without_final_and_contradictory_work():
    q = dict(bank.drills()[0], source="drill")
    waiting = coach._pending("待补充", "")
    result = tutor_step_evidence.refine(q, "a₆＝5＋6×3＝23", waiting)
    assert result["source"] == "verified" and result["missed_step"]["topic"] == "等差数列"
    assert "首" in result["feedback"] or "第 1 项" in result["feedback"]
    for text in [
        "有6个间隔吗？",
        "不是有6个间隔",
        "我把6个间隔改成5个间隔",
        "有6个间隔\n应改为5个",
    ]:
        assert tutor_step_evidence.refine(q, text, waiting) == waiting
    result = tutor_step_evidence.refine(q, "5+6×3=23\n答案:B", coach._verified(q, "B"))
    assert result["verdict"] == "ungraded" and not result["evidence"]
    assert (
        tutor_step_evidence.refine(q, "答案：C", coach._verified(q, "C")).get("missed_step") is None
    )


def test_no_repeated_credit_beyond_first_authored_transfer():
    q = dict(bank.drills()[0], source="drill")
    db = _db()
    try:
        for i in range(2):
            check = _begin(db, q, _wrong(q))["correction"]
            sample = _advance(db, q, check, "5")
            done = _advance(db, q, sample, "42", "6")
            assert (done["change"] is not None) == (i == 0)
        assert record.progress(db)["等差数列"]["attempts"] == 1
    finally:
        db.close()


def test_changed_grade_or_question_stale_and_all_variants_exhausted():
    q = dict(bank.drills()[1], source="drill")
    db = _db()
    try:
        first = _begin(db, q, _wrong(q))["correction"]
        with pytest.raises(record.StaleEdit):
            flow.advance(db, [q], {"交集"}, first["id"], 0, "submit", "-3", "")
        with pytest.raises(record.StaleEdit):
            _advance(db, {**q, "answer": "99"}, first, "-3")
        one = _advance(db, q, first, "-3")
        learn = _advance(db, q, one, "999", "999")
        assert learn["stage"] == "reteach" and not learn["prompt"] and learn["reteach"]
        two = _advance(db, q, learn, action="next")
        assert two["prompt"] != one["prompt"] and two["transfer_errors"] == 1
        failed = _advance(db, q, two, "999", "999")
        assert failed["stage"] == "review" and not failed["change"]
        with pytest.raises(record.StaleEdit):
            _advance(db, q, failed, "2")
        assert record.progress(db) == {}
    finally:
        db.close()


@pytest.mark.parametrize("source", ["text", "image"])
def test_verified_error_quote_gates_model_repairs_and_never_adds_a_second_score(source):
    q = {"id": 671, "source": "paper", "title": "学生的题", "kind": "解答题", "tags": ["等差数列"]}
    work = "d=18/3=5"
    proposal = {
        "topic": "等差数列",
        "quote": work,
        "method": "求平均变化",
        "step": {
            "prompt": "将 18 平均分到 3 段，每段是多少？",
            "answer": "6",
            "why": "18÷3 得到 6。",
        },
        "hint": "先把总变化量除以段数。",
        "reteach": "若 12 分成 3 份，则每份为 4。",
        "variants": [
            {
                "prompt": "总共上升 21 米，分成 3 个等高台阶，每阶高度？",
                "answer": "7",
                "why": "21÷3＝7。",
            },
            {"prompt": "4 段等长的线共长 32 米，一段多长？", "answer": "8", "why": "32÷4＝8。"},
        ],
    }
    model = {
        "verdict": "partial",
        "feedback": "最后一步除法有误。",
        "steps": ["正确值被隐藏"],
        "next_hint": "先核对除法。",
        "evidence": [{"source": source, "topic": "等差数列", "quote": work, "score": 0.3}],
        "repair": proposal,
    }
    grade = coach._assessment(
        coach._Review.model_validate(model), q, work if source == "text" else "", source == "image"
    )
    db = _db()
    try:
        check = _begin(db, q, grade)["correction"]
        assert check["origin"] == "model" and check["quote_source"] == source
        assert check["quote"] == work and not check["change"]
        assert "正确值被隐藏" not in json.dumps(record.attempts(db, q["tags"]), ensure_ascii=False)
        initial = _advance(db, q, check, "6")
        done = _advance(db, q, initial, "7")
        assert done["stage"] == "passed" and record.progress(db) == {}
        for patch in (
            {"quote": "别人写的式子"},
            {"topic": "无关"},
            {"step": {**proposal["step"], "answer": "2+4"}},
            {"variants": [proposal["step"]] * 2},
            {
                "variants": [
                    {**proposal["variants"][0], "work_label": "间隔"},
                    proposal["variants"][1],
                ]
            },
            {
                "variants": [
                    {**proposal["variants"][0], "work_label": "间隔", "work_answer": "3+4"},
                    proposal["variants"][1],
                ]
            },
            {"method": "https://example.invalid"},
        ):
            assert not repairs.plan_for(q, {**grade, "proposal": {**proposal, **patch}})
        assert not repairs.plan_for(q, {**grade, "proposal": None})
        with pytest.raises(ValueError):
            coach._assessment(coach._Review.model_validate(model), q, "没有这一步", False)
    finally:
        db.close()


def test_personal_answer_is_explicitly_result_only_and_topic_check_is_unscored():
    q = {
        "id": 102,
        "source": "paper",
        "title": "私人试卷",
        "kind": "单选题",
        "answer": "B",
        "tags": ["等差数列"],
        "personal_key": True,
    }
    db = _db()
    try:
        check = _begin(db, q, _wrong(q))["correction"]
        assert check["origin"] == "topic" and "个人" in check["feedback"]
        target = _advance(db, q, check, "b")
        done = _advance(db, q, target, "0")
        assert done["stage"] == "passed" and not done["change"]
        assert not record.progress(db)
    finally:
        db.close()


def test_upload_match_only_when_statement_options_topic_and_answer_agree():
    from deeptutor.services.practice.tutor_uploaded_repairs import match

    stem = "7. 已知椭圆的长半轴长为 10，短半轴长为 8，则该椭圆的离心率为（  ）。\n"
    opts = "A. 4/5   B. 0.6   C. 0.4   D. 5/4"
    q = {
        "id": 112,
        "number": 7,
        "source": "paper",
        "personal_key": True,
        "text": stem + opts,
        "answer": "B",
        "kind": "单选题",
        "tags": ["离心率"],
        "title": "我的题",
    }
    valid = match(q)
    assert valid and valid.repair.step.answer == "6"
    assert all(v.answer != "3/5" for v in valid.repair.variants)
    for change in [
        {"source": "curated"},
        {"personal_key": False},
        {"answer": "C"},
        {"kind": "多选题"},
        {"tags": ["椭圆标准方程"]},
        {"number": 6},
        {"text": ""},
        {"text": stem + opts + "请看下一题"},
        {"text": stem + opts.replace("0.4", "3/5")},
        {"text": stem + opts.replace("0.4", "1/0")},
        {"text": stem.replace("10", "1 0") + opts},
        {"text": stem.replace("10", "1⁰") + opts},
        {"text": stem.replace("10", "7") + opts},
        {"text": stem.replace("10", "11") + opts},
        {"text": stem.replace("椭圆", "双曲线") + opts},
        {"text": stem.replace("长半轴", "长轴") + opts},
        {"text": stem.replace("10", "10000000") + opts},
    ]:
        assert match({**q, **change}) is None, change
    db = _db()
    try:
        check = _begin(db, q, _wrong(q))["correction"]
        with pytest.raises(record.StaleEdit):
            _advance(db, {**q, "text": stem + opts.replace("0.4", "0.2")}, check, "6")
    finally:
        db.close()
    grade = coach._verified(q, "A")
    for line in ("c²=100+64=164", "c^2=10^2+8^2"):
        assert (
            tutor_step_evidence.refine(q, line + "\n答案：A", grade)["missed_step"]["quote"] == line
        )
    assert (
        tutor_step_evidence.refine(q, "c²=100+64\n答案：B", coach._verified(q, "B"))["verdict"]
        == "ungraded"
    )
    assert (
        tutor_step_evidence.refine(q, "c²=100+64", coach._pending("请补充", ""))["verdict"]
        == "ungraded"
    )


def test_malformed_optional_suggestion_does_not_discard_supported_feedback():
    review = coach._Review.model_validate(
        {
            "verdict": "partial",
            "feedback": "注意间隔数。",
            "steps": ["指出具体间隔。"],
            "evidence": [
                {"source": "text", "topic": "等差数列", "quote": "a6=5+6×3", "score": 0.3}
            ],
            "next_hint": "试着数一数。",
            "repair": "暂时不能出新题",
        }
    )
    assert review.repair is None and review.verdict == "partial"
