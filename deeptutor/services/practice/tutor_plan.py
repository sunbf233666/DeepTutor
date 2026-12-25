"""Plan a student's route over the current curriculum and available questions."""

from __future__ import annotations

from collections import Counter
import re
import unicodedata

from .tutor_guides import find_method

GRADES = {1: "高一", 2: "高二", 3: "高三"}
_ALIASES = {
    "等差": "等差数列",
    "数列": "等差数列",
    "椭圆": "椭圆标准方程",
    "等比": "等比数列",
    "求导": "导数运算",
    "导数": "导数与单调性",
    "函数": "函数单调性",
    "概率": "条件概率",
    "圆锥曲线": "椭圆标准方程",
    "双曲线": "双曲线标准方程",
}


def parse_grade(goal: str) -> int:
    text = re.sub(r"\s", "", unicodedata.normalize("NFKC", goal))
    found = [
        g
        for g, (cn, chinese) in enumerate((("一", "十"), ("二", "十一"), ("三", "十二")), 1)
        if re.search(
            rf"高(?:中)?[{cn}{g}]|(?:{g + 9}|{chinese})年级|grade{g + 9}(?!\d)",
            text,
            re.I,
        )
    ]
    if len(found) != 1:
        raise ValueError("请告诉我当前的一个年级，例如「我是高二学生，想学等差数列」。")
    return found[0]


def choose_start(grade: int, goal: str, topics: list[dict]) -> str:
    names = {t["name"] for t in topics}
    for name in sorted(names, key=lambda name: (len(name), name), reverse=True):
        if name in goal:
            return name
    if method := find_method(goal, names):
        return method[0]
    for key in sorted(_ALIASES, key=len, reverse=True):
        if key in goal and _ALIASES[key] in names:
            return _ALIASES[key]
    for topic in topics:
        if topic["chapter"] in goal:
            return topic["name"]
    preferred = "函数单调性" if grade == 1 else "等差数列"
    return preferred if preferred in names else topics[0]["name"]


def with_progress(course: list[dict], progress: dict, questions: list[dict]) -> list[dict]:
    counts = Counter(tag for q in questions for tag in set(q["tags"]))
    return [
        {
            **topic,
            "count": counts[topic["name"]],
            "mastery": None,
            "attempts": 0,
            "note": "",
            **progress.get(topic["name"], {}),
        }
        for topic in course
    ]


def _order(q: dict, topic: str, tried: dict, *, challenge=False):
    """Start with a keyed primary exercise, progress to a real paper before review."""
    return (
        not bool(q["answer"]),
        q["id"] in tried,
        q["tags"][0] != topic,
        q["source"] != ("curated" if challenge else "drill"),
        tried.get(q["id"], 0),
        abs(q["id"]),
    )


def _preview(q: dict, tried: dict) -> dict:
    """Always redact keys, solutions, PDF OCR, hashes and local filesystem paths."""
    item = {
        k: q[k]
        for k in ("id", "title", "tags", "options", "kind", "source", "paper", "number", "year")
    }
    item.update(
        text=q["text"] if q["id"] < 0 else "",
        tried=q["id"] in tried,
        verified=bool(q["answer"]),
        personal_key=bool(q.get("personal_key")),
        gaokao=bool(q.get("gaokao")),
    )
    return item


def public_questions(questions: list[dict], topic: str, tried: dict) -> list[dict]:
    visible = [q for q in questions if topic in q["tags"]]
    # Moving an exercise after a submission would change its number in the picker.
    return [_preview(q, tried) for q in sorted(visible, key=lambda q: _order(q, topic, {}))]


def collection(questions: list[dict], topics: list[dict], tried: dict) -> list[dict]:
    """Original exercises and reviewed exams for this grade, each question once."""
    names = {t["name"] for t in topics}
    return [
        _preview(q, tried)
        for q in questions
        if q["source"] in {"drill", "curated"}
        and q["answer"]
        and not q.get("personal_key")
        and names.intersection(q["tags"])
    ]


def recommend(
    topics: list[dict],
    questions: list[dict],
    tried: dict,
    focus: str,
    *,
    last: int | None = None,
    evidence: dict | None = None,
) -> dict | None:
    """Prioritize what was just missed, then the weakest measured topic.

    Unmeasured points do not compete as if they had a zero score. Avoid the
    last problem and prefer fresh, locally verifiable questions when possible.
    """
    available = {t["name"]: t for t in topics if t["count"]}
    weak = [t for t in available.values() if t["mastery"] is not None and t["mastery"] < 65]
    weak.sort(key=lambda t: (t["mastery"], t["attempts"]))
    missed = sorted(
        (score, name) for name, score in (evidence or {}).items() if score < 1 and name in available
    )
    order = [name for _, name in missed] + [t["name"] for t in weak] + [focus]
    if focus in available:
        order += [
            name for name, t in available.items() if t["chapter"] == available[focus]["chapter"]
        ]
    order += list(available)
    for name in dict.fromkeys(order):
        if name not in available:
            continue
        pool = [q for q in questions if name in q["tags"] and q["id"] != last]
        if not pool:
            continue
        score = available[name]["mastery"]
        strong = score is not None and score >= 65
        q = min(pool, key=lambda item: _order(item, name, tried, challenge=strong))
        if name in {n for _, n in missed}:
            reason = f"刚才在「{name}」这一步丢了分，换一道题验证思路。"
        elif score is not None and not strong:
            reason = f"「{name}」目前为 {score}%，先巩固这里。"
        elif strong and q["source"] == "curated":
            reason = f"用一道精选真题，看看能否迁移「{name}」的解法。"
        elif name == focus:
            reason = f"接着练习「{name}」，试着独立写出关键步骤。"
        else:
            reason = f"接着试试「{name}」中的问题。"
        return {"topic": name, "id": q["id"], "title": q["title"], "reason": reason}
    return None
