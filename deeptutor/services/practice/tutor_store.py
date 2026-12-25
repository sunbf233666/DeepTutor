"""Student-facing math tutor. No provider calls or file paths from the client."""

from __future__ import annotations

import asyncio
import json
import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from deeptutor.multi_user.context import get_current_user
from deeptutor.services.workspace.context import current_workspace_id

from . import tutor_bank as bank
from . import (
    tutor_coach,
    tutor_corrections,
    tutor_dialogue,
    tutor_guides,
    tutor_repairs,
    tutor_runtime,
    tutor_step_evidence,
)
from . import tutor_plan as plan
from . import tutor_record as record
from . import tutor_registration as registration
from . import tutor_vault as vault


def _page() -> str:
    origin = os.environ.get("DEEPTUTOR_TUTOR_PUBLIC_URL", "http://127.0.0.1:3785/learning/tutor")
    url = urlsplit(origin)
    query = dict(parse_qsl(url.query, keep_blank_values=True))
    query["dt_workspace"] = current_workspace_id()
    return urlunsplit(url._replace(query=urlencode(query)))


def _profile(db) -> dict:
    profile = record.profile(db)
    if not profile:
        raise ValueError("请先填写年级，建立数学学习地图。")
    return profile


def _topics(db, profile: dict, questions: list[dict]) -> list[dict]:
    return plan.with_progress(bank.curriculum(profile["grade"]), record.progress(db), questions)


def _validate(topics: list[dict], topic: str) -> dict:
    for item in topics:
        if item["name"] == topic:
            return item
    raise ValueError("这个知识点不在当前年级的学习地图中，请先切换课程。")


def _sync(*, register=False) -> dict:
    # Re-read after the learner's change has committed. Serialize publishing so
    # a slow export from a second window cannot replace a more recent result.
    with record.connect(write=True) as db:
        profile = _profile(db)
        questions = bank.questions()
        topics = _topics(db, profile, questions)
        mistakes = record.mistakes(db, topics, questions)
        try:
            root = registration.vault_root()
            info = vault.export_vault(
                root,
                {**profile, "grade": plan.GRADES[profile["grade"]], "mistakes": mistakes},
                topics,
                _page(),
            )
        except (ValueError, OSError, TimeoutError) as exc:
            message = (
                str(exc) if isinstance(exc, ValueError) else "无法写入学习库，请检查目录权限。"
            )
            info = {"error": message, "conflicts": [], "skipped": []}
        if register and "error" not in info:
            kb = registration.register_study_vault(root)
            db.execute("UPDATE profile SET knowledge_base=? WHERE id=1", (kb,))
        db.execute("UPDATE profile SET vault=? WHERE id=1", (record.encode(info),))
    return info


def _status(profile: dict) -> dict:
    result = json.loads(profile["vault"]) if profile["vault"] else {"error": "等待同步"}
    if not get_current_user().is_admin:
        result.pop("path", None)
    return {**result, "knowledge_base": profile["knowledge_base"]}


def state(topic: str = "") -> dict:
    status = tutor_runtime.model_state()
    rehearsal = os.environ.get("DEEPTUTOR_TUTOR_REHEARSAL") == "1"
    questions = bank.questions()
    with record.connect() as db:
        profile = record.profile(db)
        total = {
            source: sum(q["source"] == source for q in questions)
            for source in ("drill", "curated", "paper")
        }
        total["personal_keys"] = sum(bool(q.get("personal_key")) for q in questions)
        if not profile:
            return {"profile": None, "model": status, "bank": total, "rehearsal": rehearsal}
        topics = _topics(db, profile, questions)
        name = topic or profile["focus"]
        active = _validate(topics, name)
        tried = record.tried(db)
        source = bank.textbook(name)
        recent = record.attempts(db, [t["name"] for t in topics], limit=5)
        last = recent[0]["review"]["question_id"] if recent else None
        return {
            "profile": {"grade": plan.GRADES[profile["grade"]], "goal": profile["goal"]},
            "rehearsal": rehearsal,
            "topics": [
                {key: t[key] for key in ("name", "book", "chapter", "attempts", "mastery", "count")}
                | {"has_note": bool(t["note"]), "methods": tutor_guides.keywords(t["name"])}
                for t in topics
            ],
            "current": {**active, "page": source[1] if source else None},
            "model": status,
            "bank": total,
            "vault": _status(profile),
            "questions": plan.public_questions(questions, name, tried),
            "collection": plan.collection(questions, topics, tried),
            "recommendation": plan.recommend(topics, questions, tried, name, last=last),
            "history": record.messages(db, name),
            "attempts": record.attempts(db, [name]),
            "checks": record.current_checks(db, {q["id"] for q in questions if name in q["tags"]}),
            "recent": recent,
            "mistakes": record.mistakes(db, topics, questions),
        }


def method_check(topic: str, title: str, answer: str) -> dict:
    """An open-book self-check is deliberately separate from graded practice."""
    with record.connect() as db:
        _validate(bank.curriculum(_profile(db)["grade"]), topic)
    return tutor_guides.evaluate(topic, title, answer)


def create(goal: str) -> dict:
    goal = goal.strip()
    if not goal or len(goal) > 240 or "\x00" in goal:
        raise ValueError("请用 240 字以内的一句话介绍你的年级和学习目标。")
    grade = plan.parse_grade(goal)
    focus = plan.choose_start(grade, goal, bank.curriculum(grade))
    with record.connect(write=True) as db:
        record.configure(db, grade, goal, focus)
    _sync(register=True)
    return state()


def sync(*, read: bool = False) -> int:
    changes = {}
    conflicts = {}
    if read:
        with record.connect(write=True) as db:
            profile = _profile(db)
            topics = _topics(db, profile, bank.questions())
            changes = vault.read_notes(registration.vault_root(), topics, conflicts=conflicts)
            for name, note in changes.items():
                record.note(db, name, note)
    # Recheck the on-disk pages and publish their current conflict list.
    # An incomplete vault cannot be registered. Keep its existing connection.
    _sync(register=not conflicts)
    if conflicts and not changes:
        raise ValueError(next(iter(conflicts.values())))
    return len(changes)


def download() -> bytes:
    info = _sync()
    if info.get("error"):
        raise ValueError(info["error"])
    return vault.zip_vault(registration.vault_root())


def save_note(topic: str, text: str, previous: str) -> None:
    with record.connect(write=True) as db:
        _validate(bank.curriculum(_profile(db)["grade"]), topic)
        record.note(db, topic, text, expected=previous)
        db.execute("UPDATE profile SET focus=? WHERE id=1", (topic,))
    _sync()


def _prepare(topic: str, request_id: str, qid: int | None = None) -> dict:
    with record.connect() as db:
        profile = _profile(db)
        topics = _topics(db, profile, [])
        _validate(topics, topic)
        prior = record.replay(db, request_id, topic, qid)
        if prior:
            return {"prior": prior}
        if qid is None:
            latest = record.attempts(db, [topic], limit=1)
            return {
                "history": record.messages(db, topic),
                "topics": topics,
                # attempts() only selects the original card or a skill updated
                # by this review. Bind the excerpt to the card being discussed.
                "latest": {**latest[0], "topic": topic} if latest else None,
            }
    selected = next((q for q in bank.questions() if q["id"] == qid and topic in q["tags"]), None)
    if not selected:
        raise ValueError("当前知识点没有这道题，请刷新题库后重试。")
    return {"question": selected}


def _finish_chat(topic: str, request_id: str, message: str, answer: dict) -> dict:
    with record.connect(write=True) as db:
        prior = record.replay(db, request_id, topic)
        if prior:
            return prior
        topics = _topics(db, _profile(db), [])
        _validate(topics, topic)
        target = _validate(topics, answer["topic"])
        addition = answer["addition"].strip()
        if addition:
            before = target["note"]
            if addition in before.splitlines():
                answer = {**answer, "addition": "", "reply": "这条结论已经在笔记里了。"}
            else:
                record.note(db, target["name"], (before + "\n" + addition).strip())
        db.execute(
            "INSERT INTO dialogue(request_id,topic,message,response) VALUES (?,?,?,?)",
            (request_id, topic, message, record.encode(answer)),
        )
        db.execute("UPDATE profile SET focus=? WHERE id=1", (topic,))
    if answer["addition"]:
        _sync()
    return answer


async def chat(
    topic: str, request_id: str, message: str, use_ai: bool, model_revision: str = ""
) -> dict:
    message = message.strip()
    if not message or len(message) > 2000 or "\x00" in message:
        raise ValueError("请填写 1 至 2000 字的数学问题或结论。")
    context = await asyncio.to_thread(_prepare, topic, request_id)
    if "prior" in context:
        return context["prior"]
    selected = await asyncio.to_thread(tutor_runtime.require, model_revision) if use_ai else None
    with tutor_runtime.use_model(selected):
        answer = await tutor_dialogue.chat_about(
            message=message, current=topic, use_ai=use_ai, **context
        )
    return await asyncio.to_thread(_finish_chat, topic, request_id, message, answer)


def _finish_attempt(
    topic: str, request_id: str, question: dict, solution: str, has_image: bool, grade: dict
) -> dict:
    qid = question["id"]
    questions = bank.questions()
    with record.connect(write=True) as db:
        profile = _profile(db)
        _validate(bank.curriculum(profile["grade"]), topic)
        prior = record.replay(db, request_id, topic, qid)
        if prior:
            return prior
        # A paper or its personal answer may have changed during a model call.
        current = next((q for q in questions if q["id"] == qid), None)
        if current is None or tutor_repairs.signature(current) != tutor_repairs.signature(question):
            raise record.StaleEdit("题目或参考答案已变化，请刷新后重新作答。")
        changes = record.record_evidence(db, grade, question["tags"])
        tried = record.tried(db)
        tried[qid] = tried.get(qid, 0) + 1
        route = plan.recommend(
            _topics(db, profile, questions),
            questions,
            tried,
            topic,
            last=qid,
            evidence=grade["evidence"],
        )
        result = {k: grade[k] for k in ("verdict", "feedback", "steps", "next_hint", "source")}
        result.update(question_id=qid, changes=changes, recommendation=route)
        attempt = db.execute(
            """INSERT INTO attempts(request_id,topic,question_id,title,solution,has_image,review)
            VALUES(?,?,?,?,?,?,?)""",
            (request_id, topic, qid, question["title"], solution, has_image, record.encode(result)),
        )
        tutor_corrections.begin(db, attempt.lastrowid, question, grade, result)
        db.execute("UPDATE profile SET focus=? WHERE id=1", (topic,))
    if changes:
        _sync()
    return result


def check_correction(key: str, revision: int, action: str, answer: str, working: str) -> dict:
    with record.connect(write=True) as db:
        names = {t["name"] for t in bank.curriculum(_profile(db)["grade"])}
        review, changed = tutor_corrections.advance(
            db, bank.questions(), names, key, revision, action, answer, working
        )
    if changed:
        _sync()
    return review


async def submit(
    topic: str,
    request_id: str,
    question_id: int,
    solution: str,
    image: str | None,
    use_ai: bool,
    model_revision: str = "",
) -> dict:
    solution = solution.strip()
    if not (solution or image) or len(solution) > 6000 or "\x00" in solution:
        raise ValueError("请填写解题过程（最多 6000 字）或上传图片。")
    if image and not use_ai:
        raise ValueError("本地核对只处理文字，请确认使用 AI 后再提交图片。")
    context = await asyncio.to_thread(_prepare, topic, request_id, question_id)
    if "prior" in context:
        return context["prior"]
    question = context["question"]
    selected = None
    if use_ai:
        selected = await asyncio.to_thread(
            tutor_runtime.require, model_revision, bool(image) or question_id > 0
        )
    if question_id > 0 and use_ai:
        from .tutor_image import as_jpeg

        original = await asyncio.to_thread(bank.question_image, question_id)
        if not original:
            raise ValueError("原卷题图缺失，请检查题库后重试。")
        # A selected question image is the authoritative source. PDF text can
        # include neighboring answers or misread formulae. Never send a paper.
        question = {
            **question,
            "text": "",
            "title": "试题原图",
            "image": await asyncio.to_thread(as_jpeg, original),
        }
    with tutor_runtime.use_model(selected):
        result = await tutor_coach.assess_solution(
            question=question, solution=solution, image=image, use_ai=use_ai
        )
    if not image and not use_ai:
        result = tutor_step_evidence.refine(question, solution, result)
    return await asyncio.to_thread(
        _finish_attempt, topic, request_id, context["question"], solution, bool(image), result
    )
