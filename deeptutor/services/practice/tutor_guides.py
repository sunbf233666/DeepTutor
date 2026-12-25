"""Searchable, handwritten lessons. Self-check keys stay on the server."""

from __future__ import annotations

from functools import lru_cache
import re
import unicodedata

from .tutor_coach import numeric_answer
from .tutor_guide_types import Guide
from .tutor_guides_advanced import GUIDES as ADVANCED
from .tutor_guides_conics import GUIDES as CONICS
from .tutor_guides_core import GUIDES as CORE
from .tutor_guides_elective import GUIDES as ELECTIVE
from .tutor_guides_required_one import GUIDES as REQUIRED_ONE
from .tutor_guides_required_two import GUIDES as REQUIRED_TWO
from .tutor_guides_sequences import GUIDES as SEQUENCES
from .tutor_method_drills import LINKS

# Keep the original entry point for each topic. Later methods teach a different
# approach or a second common exam setting, with their own independent check.
_MORE = {**REQUIRED_ONE, **REQUIRED_TWO, **ELECTIVE}
GUIDES = {
    name: (*methods, *_MORE.get(name, ()))
    for name, methods in {**CORE, **ADVANCED, **CONICS, **SEQUENCES}.items()
}


def _compact(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).lower()
    return re.sub(r"[\s*·×^{}()]", "", text)


def public(topic: str) -> list[dict]:
    """Return independent, explicitly projected copies, without the answer or its explanation."""
    return [
        {
            "title": method.title,
            "cue": method.cue,
            "formulas": list(method.formulas),
            "problem": method.problem,
            "steps": list(method.steps),
            "trap": method.trap,
            "prompt": method.check.prompt,
            "aliases": list(method.aliases),
            **(
                {"question_id": question_id}
                if (question_id := LINKS.get(topic, {}).get(method.title.partition(" · ")[0]))
                else {}
            ),
        }
        for method in GUIDES.get(topic, ())
    ]


def keywords(topic: str) -> list[str]:
    return list(
        dict.fromkeys(token for g in GUIDES.get(topic, ()) for token in (g.title, *g.aliases))
    )


@lru_cache(maxsize=1)
def _index() -> tuple[tuple[str, str, Guide], ...]:
    return tuple(
        (word, topic, guide)
        for topic, methods in GUIDES.items()
        for guide in methods
        for name in (guide.title, *guide.aliases)
        if len(word := _compact(name)) >= 3 or word == "裂项"
    )


def find_method(message: str, topics, current: str = "") -> tuple[str, Guide] | None:
    """Prefer a named method, using the current topic only to break ties."""
    text = _compact(message)
    # A generic word like “焦点” or “斜率” must not hijack an unrelated question.
    matches = [
        (len(word), topic in text, topic == current, topic, guide)
        for word, topic, guide in _index()
        if topic in topics and word in text and word not in {"焦半径", "距离和", "距离差"}
    ]
    if not matches:
        return None
    *_, name, method = max(matches, key=lambda entry: entry[:3])
    return name, method


def for_message(topic: str, message: str) -> Guide | None:
    match = find_method(message, {topic})
    if match:
        return match[1]
    if re.search("详解|从头|一步步|分步|怎么推|推导|详细|举个例|讲一遍|完整例题", message):
        return next(iter(GUIDES.get(topic, ())), None)
    return None


def evaluate(topic: str, title: str, value: str) -> dict:
    method = next((g for g in GUIDES.get(topic, ()) if g.title == title), None)
    if not method:
        raise ValueError("知识点或方法已更新，请重新打开学习卡。")
    number = numeric_answer(value)
    if number is None:
        raise ValueError("请只填一个数，例如 -3、0.25 或 1/4。分母不能是 0。")
    correct = number == numeric_answer(method.check.answer)
    return {
        "correct": correct,
        "feedback": method.check.why if correct else "再试一次。" + method.trap,
    }
