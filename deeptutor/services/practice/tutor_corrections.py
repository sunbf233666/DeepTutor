"""Persisted, two-stage checks. Only server-side keys can advance the learner."""

from __future__ import annotations

import json
import re
from uuid import uuid4

from . import tutor_record as record
from . import tutor_repairs as repairs
from .tutor_coach import numeric_answer


def begin(db, attempt: int, question: dict, grade: dict, review: dict) -> None:
    """Store private material separately from attempts, chat, replay, and exports."""
    plan = repairs.plan_for(question, grade)
    if not plan:
        return
    key = str(uuid4())
    db.execute(
        "INSERT INTO tutor_corrections(id,attempt,question_id,plan) VALUES(?,?,?,?)",
        (key, attempt, question["id"], record.encode(plan)),
    )
    check = {
        "id": key,
        "revision": 0,
        "stage": "repair",
        "method": plan["method"],
        "origin": plan["origin"],
        "topic": plan["skill"],
        "prompt": plan["step"]["prompt"],
        "quote": plan["quote"],
        "quote_source": plan["quote_source"],
        "repair_errors": 0,
        "transfer_errors": 0,
        "feedback": "",
        "reteach": "",
        "work_label": "",
        "history": [],
        "change": None,
    }
    if plan["origin"] == "topic":
        check["feedback"] = "个人卷只有结果可核对。后续是同知识点自测，不能确认具体错步或方法迁移。"
    elif plan["origin"] == "template":
        check["feedback"] = "题干与个人答案符合本地题型。请先对照题图核实条件，换题仅作自测。" + (
            "没有明确错式，先试做一个关键步骤。" if not check["quote"] else ""
        )
    elif not check["quote"]:
        check["feedback"] = (
            "先独立完成原题的一个关键步骤。它能帮助定位卡点，不能据此断定你刚才错在这里。"
        )
    elif plan["origin"] == "reviewed" and grade["source"] == "verified":
        check["feedback"] = "本地只识别了引用的这一步，请先在下方订正。"
    elif plan["origin"] == "reviewed" and grade["source"] == "model":
        check["feedback"] = "以上是 AI 标出的原句。下面用这道题已核实的关键步骤再检查一次。"
    review.update(
        steps=[],
        correction=check,
        next_hint="先独立试一次，答错会给提示。订正这一步不加分。",
    )
    db.execute("UPDATE attempts SET review=? WHERE id=?", (record.encode(review), attempt))


def _answer(value: str, expected: str) -> bool:
    value = value.strip()
    if re.fullmatch(r"[A-D]{1,4}", expected):
        choice = re.sub(r"[\s、,，]", "", value.upper())
        if not re.fullmatch(r"[A-D]{1,4}", choice) or len(set(choice)) != len(choice):
            raise ValueError("请填原题选项字母，多个选项可以连写。")
        return set(choice) == set(expected)
    result = numeric_answer(value)
    if result is None:
        raise ValueError("请只填一个准确数值，例如 -3、0.75 或 3/4。格式错误不会扣分。")
    return result == numeric_answer(expected)


def _transfer(plan: dict, check: dict):
    item = plan["variants"][check["transfer_errors"]]
    check.update(
        stage="transfer", prompt=item["prompt"], work_label=item.get("work_label", ""), reteach=""
    )


def _progress(db, plan: dict, check: dict, qid: int) -> bool:
    if not plan["can_score"]:
        check["feedback"] += " 这次练习不改变掌握度。"
        return False
    # Solving the same authored transfer repeatedly is not independent evidence.
    prior = db.execute(
        "SELECT 1 FROM tutor_corrections WHERE question_id=? AND credited=1 LIMIT 1", (qid,)
    ).fetchone()
    if prior:
        check["feedback"] += " 此题的换题验证已计过一次，不重复加分。"
        return False
    topic = plan["skill"]
    changes = record.record_evidence(db, {"verdict": "correct", "evidence": {topic: 1.0}}, [topic])
    check["change"] = changes[0]
    return True


def _submit(db, plan: dict, review: dict, value: str, working: str) -> bool:
    check = review["correction"]
    repair = check["stage"] == "repair"
    item = plan["step"] if repair else plan["variants"][check["transfer_errors"]]
    if working and "work_answer" not in item:
        raise ValueError("当前问题只需填写一个结果，请刷新后重试。")
    method_ok = _answer(working, item["work_answer"]) if "work_answer" in item else None
    answer_ok = _answer(value, item["answer"])
    ok = answer_ok and method_ok is not False
    log = {
        "stage": check["stage"],
        "prompt": item["prompt"],
        "answer": value.strip(),
        "working": working.strip(),
        "work_label": item.get("work_label", ""),
        "method_ok": method_ok,
        "answer_ok": answer_ok,
        "correct": ok,
    }
    check["history"] = (check["history"] + [log])[-8:]
    if repair:
        if ok:
            _transfer(plan, check)
            check["feedback"] = "这一步已改对。" + item["why"]
            review["next_hint"] = "现在换一个题面，独立完成后再决定是否补讲。"
        else:
            check["repair_errors"] += 1
            check["feedback"] = "这一步还没改对。" + plan["hint"]
            if check["repair_errors"] >= 2:
                check["reteach"] = plan["reteach"]
        return False

    check.update(prompt="", work_label="")
    overview = item["why"]
    if "work_answer" in item:
        overview = f"先核对「{item['work_label']}」，应填 {item['work_answer']}。" + overview
    if ok:
        check.update(stage="passed", feedback="换题答对了。" + overview)
        review["next_hint"] = "回原题从头独立做一遍，核对完整结果。"
        # Leave the full original solution sealed until the learner retries it independently.
        return _progress(db, plan, check, review["question_id"])

    check["transfer_errors"] += 1
    if method_ok is False and answer_ok:
        reason = "结果对了，但关键一步还没对。"
    elif method_ok and not answer_ok:
        reason = "关键一步对了，后面的计算还要检查。"
    else:
        reason = "这次换题还没通过。"
    retry = check["transfer_errors"] < len(plan["variants"])
    check.update(
        stage="reteach" if retry else "review",
        feedback=reason + " " + overview,
        reteach=(
            "关键步骤已经正确。保留这个数，重新核对代入顺序、正负号和题目最终要求的量。"
            if method_ok and not answer_ok
            else plan["reteach"]
        ),
    )
    review["next_hint"] = (
        "先看补讲，再独立做另一道题。" if retry else "先回知识卡补学，再从原题开始练习。"
    )
    if not retry:
        review["steps"] = plan["reference"]
    return False


def advance(
    db,
    questions: list[dict],
    names: set[str],
    key: str,
    revision: int,
    action: str,
    value: str,
    working: str,
) -> tuple[dict, bool]:
    """Called inside BEGIN IMMEDIATE. A retry is idempotent, a stale tab cannot grade."""
    row = db.execute(
        """SELECT c.*,a.topic,a.review FROM tutor_corrections c
        JOIN attempts a ON a.id=c.attempt WHERE c.id=? AND NOT EXISTS (
            SELECT 1 FROM attempts b WHERE b.question_id=c.question_id AND b.id>c.attempt
            AND json_extract(b.review,'$.verdict') IN ('correct','incorrect','partial')
        )""",
        (key,),
    ).fetchone()
    if not row:
        raise record.StaleEdit("这次验证已被新作答替代或不在当前学习库，请刷新再试。")
    question = next((q for q in questions if q["id"] == row["question_id"]), None)
    plan = json.loads(row["plan"])
    review = json.loads(row["review"])
    check = review["correction"]
    if (
        not question
        or row["topic"] not in names
        or plan["skill"] not in names
        or repairs.signature(question) != plan["signature"]
    ):
        raise record.StaleEdit("课程、试题或答案已变化，请重新打开这道题。")
    request = record.encode({"action": action, "answer": value.strip(), "working": working.strip()})
    if revision != row["revision"]:
        if revision + 1 == row["revision"] and request == row["last_input"]:
            return review, False
        raise record.StaleEdit("订正进度已变化，请刷新后继续最新一步。")
    credit = False
    if action == "next" and check["stage"] == "reteach" and not value and not working:
        _transfer(plan, check)
        check["feedback"] = "这次换了条件，独立写出答案。"
        review["next_hint"] = "做对新题才能通过，阅读补讲不计分。"
    elif action == "submit" and check["stage"] in {"repair", "transfer"}:
        credit = _submit(db, plan, review, value, working)
    else:
        raise record.StaleEdit("这一阶段不能执行该操作，请刷新后继续。")
    check["revision"] += 1
    db.execute(
        "UPDATE tutor_corrections SET revision=?,last_input=?,credited=? WHERE id=?",
        (check["revision"], request, int(credit), key),
    )
    db.execute("UPDATE attempts SET review=? WHERE id=?", (record.encode(review), row["attempt"]))
    return review, True
