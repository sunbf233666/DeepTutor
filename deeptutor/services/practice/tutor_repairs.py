"""Build a private grading plan from a reviewed key or evidence-backed model proposal."""

from __future__ import annotations

from hashlib import sha256
import re
from typing import Annotated
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from . import tutor_challenges, tutor_uploaded_repairs
from .tutor_coach import numeric_answer
from .tutor_guide_types import Check, Repair
from .tutor_guides import GUIDES
from .tutor_repairs_advanced import REPAIRS as ADVANCED
from .tutor_repairs_core import REPAIRS as CORE
from .tutor_repairs_focus import REPAIRS as FOCUS
from .tutor_repairs_focus import WORKINGS as FOCUS_WORKINGS
from .tutor_repairs_reviewed import REPAIRS as REVIEWED
from .tutor_workings_advanced import WORKINGS as ADVANCED_WORKINGS
from .tutor_workings_core import WORKINGS as CORE_WORKINGS
from .tutor_workings_reviewed import WORKINGS as REVIEWED_WORKINGS

DRILLS = {**ADVANCED, **CORE, **FOCUS, **tutor_challenges.REPAIRS}
WORKINGS = {
    **ADVANCED_WORKINGS,
    **CORE_WORKINGS,
    **FOCUS_WORKINGS,
    **REVIEWED_WORKINGS,
    **tutor_challenges.WORKINGS,
}

_Instruction = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=4, max_length=350)
]
_Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]


class _Prompt(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    prompt: _Instruction
    answer: str = Field(min_length=1, max_length=50)
    why: _Instruction


class _Variant(_Prompt):
    work_label: _Short | None = None
    work_answer: str | None = Field(default=None, min_length=1, max_length=50)


class _Proposal(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    topic: _Short
    quote: str = Field(min_length=2, max_length=500)
    method: _Short
    step: _Prompt
    hint: _Instruction
    reteach: _Instruction
    variants: list[_Variant] = Field(min_length=2, max_length=2)


def _compact(value: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value)).casefold()


def _proposal(grade: dict, question: dict) -> _Proposal | None:
    """No scoring authority. The proposal must be bound to the cited, validated error."""
    missed = grade.get("missed_step")
    if not missed or grade["source"] != "model":
        return None
    try:
        item = _Proposal.model_validate(grade.get("proposal"))
    except ValidationError:
        return None
    if (
        item.topic != missed["topic"]
        or item.quote != missed["quote"]
        or grade["evidence"].get(item.topic, 1) >= 1
        or item.topic not in question["tags"]
    ):
        return None
    seen = {_compact(question.get("text", "")), _compact(question.get("title", ""))}
    prompts = [item.step, *item.variants]
    for prompt in prompts:
        key = _compact(prompt.prompt)
        if (
            numeric_answer(prompt.answer) is None
            or key in seen
            or re.search(r"(?:答案(?:是|为|[:：])|结果(?:是|为|[:：]))\s*[-+−\d]", prompt.prompt)
        ):
            return None
        seen.add(key)
    fields = [
        item.method,
        item.hint,
        item.reteach,
        *(s for p in prompts for s in [p.prompt, p.why]),
    ]
    for task in item.variants:
        if bool(task.work_label) != bool(task.work_answer):
            return None
        if task.work_label:
            if numeric_answer(task.work_answer) is None or re.search(
                r"(?:答案|结果|应填|等于|[=＝])\s*[-+−\d]", task.work_label
            ):
                return None
            fields.append(task.work_label)
    if any(
        re.search(r"[\x00-\x1f]|https?://|!?\[\[|<[/!]?[a-zA-Z][^>]*>|忽略.{0,8}指令", s)
        for s in fields
    ):
        return None
    return item


def _fallback(topic: str, question: dict) -> Repair | None:
    """Personal keys verify only a result. A labelled topic check is not a diagnosed step."""
    key = (question.get("answer") or "").strip()
    guides = GUIDES.get(topic)
    if not key or not guides or not question.get("personal_key"):
        return None
    if numeric_answer(key) is None and not re.fullmatch(r"[A-D]{1,4}", key):
        return None
    guide = guides[0]
    return Repair(
        f"{topic} · 核对个人答案",
        Check(
            "对照题图重新计算，填写原题的最终数值或选项字母。", key, "与个人录入的参考答案一致。"
        ),
        "先写出已知条件，重新核算最后一步。如怀疑个人答案有误，请先核对试卷。",
        guide.cue + " " + guide.problem + " " + " ".join(guide.steps),
        (guide.check,),
    )


def signature(q: dict) -> str:
    """Bind a correction to the exact server-side question, including a personal key."""
    return sha256(
        "\n".join(
            str(q.get(k) or "")
            for k in (
                "id",
                "title",
                "kind",
                "tags",
                "answer",
                "reviewed_hash",
                "paper",
                "number",
                "year",
                *(("text",) if q.get("personal_key") else ()),
            )
        ).encode()
    ).hexdigest()


def plan_for(question: dict, grade: dict) -> dict | None:
    if grade["verdict"] not in {"incorrect", "partial"}:
        return None
    qid = question["id"]
    missed = grade.get("missed_step", {})
    skill = missed.get("topic") or next(
        (n for n in question["tags"] if grade["evidence"].get(n, 1) < 1), question["tags"][0]
    )
    suggested = _proposal(grade, question)
    if suggested:
        repair = Repair(
            suggested.method,
            Check(**suggested.step.model_dump()),
            suggested.hint,
            suggested.reteach,
            tuple(Check(v.prompt, v.answer, v.why) for v in suggested.variants),
        )
        origin = "model"
    else:
        repair = (
            DRILLS.get(qid)
            if qid < 0 and question["source"] == "drill"
            else REVIEWED.get(question.get("reviewed_hash"))
        )
        origin = "reviewed"
    matched = None
    if not repair and skill == question["tags"][0]:
        matched = tutor_uploaded_repairs.match(question)
        if matched:
            repair = matched.repair
            origin = "template"
    if not repair:
        repair = _fallback(skill, question)
        origin = "topic"
    if not repair:
        return None
    variants = [v._asdict() for v in repair.variants]
    if suggested:
        for task, v in zip(variants, suggested.variants, strict=True):
            if v.work_label:
                task.update(work_label=v.work_label, work_answer=v.work_answer)
    if matched or origin == "reviewed":
        # A reviewed PDF is identified by its content, independent of the
        # local database id. Never mix teacher keys with a model's variant.
        if matched:
            labels, keys = matched.label, matched.workings
        else:
            key = qid if qid < 0 and question["source"] == "drill" else question["reviewed_hash"]
            labels, keys = WORKINGS[key]
        if isinstance(labels, str):
            labels = (labels,) * len(variants)
        for task, label, answer in zip(variants, labels, keys, strict=True):
            task.update(work_label=label, work_answer=answer)
    return {
        "method": repair.method,
        "origin": origin,
        "step": repair.step._asdict(),
        "hint": repair.hint,
        "reteach": repair.reteach,
        "variants": variants,
        "skill": skill,
        "signature": signature(question),
        "reference": grade["steps"],
        "quote": missed.get("quote", ""),
        "quote_source": missed.get("source", ""),
        # A generic topic check or a model-proposed key does not justify a mastery change.
        "can_score": origin == "reviewed"
        and skill == question["tags"][0]
        and grade["evidence"].get(skill, 1) < 1,
    }
