"""Conservative recognition of a few common, explicit mistakes in typed work.

Only stand-alone equalities on authored drills or matched personal papers are supported.
Do not infer the student's reasoning from a selected option or an OCR guess.
"""

from __future__ import annotations

import re
import unicodedata

from . import tutor_challenges, tutor_uploaded_repairs
from .tutor_coach import _answer_parts
from .tutor_evidence_advanced import MISTAKES as ADVANCED
from .tutor_evidence_core import MISTAKES as CORE

# Each trigger is a complete line. A negation, question, chain of competing
# attempts, or a corrected line cannot be treated as a known false assertion.
_MISTAKES = {
    **CORE,
    **ADVANCED,
    **tutor_challenges.MISTAKES,
    -1: (
        r"(?:a6=)?5\+6(?:[×*·]?d|[×*·]3)(?:=23)?|(?:有|共有)?6个间隔|(?:要)?加(?:了)?6次公差",
        "把第 1 项也算作一次增加了。请只数相邻两项之间的空隙。",
    ),
    -4: (
        r"(?:a4=)?3[×*·]?\(-2\)\^?4(?:=48)?",
        "指数用了项号。请检查从首项到目标项究竟乘过几次公比，再判断正负号。",
    ),
    -7: (
        r"c(?:\^?2=25\+9(?:=34)?|=√\(25\+9\)|=√34)",
        "这里把椭圆当成了双曲线。先根据长轴方向确定焦点在哪条轴上。",
    ),
    -10: (
        r"c(?:\^?2=100\+64(?:=164)?|=√\(100\+64\)|=√164|=100-64(?:=36)?|=36|=12)",
        "这一行的半焦距不满足椭圆的轴长关系。区分 c 和 c²，也要区分半焦距和焦距。",
    ),
    -11: (
        r"c(?:\^?2=144-25(?:=119)?|=√\(144-25\)|=√119|=169)",
        "双曲线的半焦距应比实半轴更长。核对平方关系和开平方的步骤。",
    ),
    -501: (
        r"(?:2s(?:的)?末项|2s(?:的)?尾项|2s-s(?:的)?末项|2s-s(?:的)?尾项)=(?:5[×*·]2\^5(?:=160)?|160|6[×*·]2\^6(?:=384)?|384)",
        "乘公比后，末列没有配对的项写错了。比较系数和指数分别发生了什么变化。",
    ),
    -502: (
        r"3t-t=(?:t|3t|4t)",
        "错位相减后左边的倍数算错了。请把两个 T 前面的系数分别写出。",
    ),
    -505: (
        r"b/a=12/5",
        "纵轴开口时，渐近线斜率与 b/a 的对应关系写反了。",
    ),
}


def refine(question: dict, solution: str, grade: dict) -> dict:
    qid = question["id"]
    if grade["source"] == "model":
        return grade
    if question["source"] == "drill" and qid in _MISTAKES:
        pattern, feedback = _MISTAKES[qid]
    elif grade["source"] == "verified" and (matched := tutor_uploaded_repairs.match(question)):
        # Never score uploaded work from OCR. Refine a result already checked
        # against the personal key, or abstain when the two conflict.
        pattern, feedback = matched.wrong_line, matched.feedback
    else:
        return grade
    work, _ = _answer_parts(solution)
    if len(work) != 1:
        return grade
    line = work[0].strip()
    if any(ch in line for ch in "⁰¹²³⁴⁵⁶⁷⁸⁹"):
        line_with_powers = re.sub(
            r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+", lambda m: "^" + unicodedata.normalize("NFKC", m[0]), line
        )
    else:
        line_with_powers = line
    key = unicodedata.normalize("NFKC", line_with_powers).lower().replace("−", "-")
    if not re.fullmatch(pattern, "".join(key.split()).rstrip("。")):
        return grade
    topic = question["tags"][0]
    if grade["verdict"] == "correct":
        return {
            **grade,
            "verdict": "ungraded",
            "source": "ungraded",
            "evidence": {},
            "feedback": "最终答案与参考答案一致，但过程存在冲突。" + feedback + " 本次暂不计分。",
            "steps": [],
            "next_hint": "重新写出这个步骤和最终答案后，再提交一次。",
        }
    score = grade["evidence"] if grade["verdict"] != "ungraded" else {topic: 0.0}
    return {
        **grade,
        "verdict": "incorrect",
        "source": "verified",
        "feedback": feedback,
        "steps": [question["explanation"]] if question.get("explanation") else grade["steps"],
        "evidence": score,
        "missed_step": {"topic": topic, "quote": line, "source": "text"},
    }
