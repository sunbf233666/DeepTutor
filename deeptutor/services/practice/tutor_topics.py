"""Conservative, local destination selection for a single learner note."""

from __future__ import annotations

import re

from .exam_schema import CURRICULUM
from .tutor_guides import find_method

_CHAPTER = {name: chapter for _, _, chapter, names in CURRICULUM for name in names.split()}
# These are common words outside mathematics. Require a clear mathematical
# context in ordinary prose. An explicit destination can always use the name.
_AMBIGUOUS = {"组合", "排列", "交集", "并集", "补集", "极差"}
_SHORT = (
    (r"组合数|组合公式|不计顺序的组合", "组合"),
    (r"排列数|排列公式|全排列", "排列"),
    (r"集合的?交集|交集运算|交集为", "交集"),
    (r"集合的?并集|并集运算|并集为", "并集"),
    (r"集合的?补集|补集运算|补集为", "补集"),
    (r"数据的?极差|样本极差|极差为", "极差"),
    (r"导数(?:可以|能|可)?(?:用来|来)?(?:判断|研究|分析|求)函数的?单调性", "导数与单调性"),
    (r"错位相减|裂项相消|倒序相加", "数列求和"),
    (r"公差", "等差数列"),
    (r"公比", "等比数列"),
    (r"前[nN]项的?和", "前n项和"),
    (r"椭圆的(?:标准)?方程", "椭圆标准方程"),
    (r"椭圆", "椭圆的几何性质"),
    (r"双曲线的(?:标准)?方程", "双曲线标准方程"),
    (r"(?:双曲线的?)?渐近线", "双曲线渐近线"),
    (r"双曲线", "双曲线的几何性质"),
    (r"抛物线的?(?:定义|准线)", "抛物线定义"),
    (r"抛物线", "抛物线标准方程"),
    (r"奇函数|偶函数", "函数奇偶性"),
    (r"(?<!平)方差|标准差", "方差与标准差"),
)
# A slope can be a property of an asymptote or of a tangent. Only use a
# generic property as a fallback when no more specific subject was given.
_FALLBACK = (
    (r"导数.{0,12}极值", "导数与极值"),
    (r"导数.{0,12}单调", "导数与单调性"),
    (r"导数.{0,12}最值", "导数与最值"),
    (r"求导|导数", "导数运算"),
    (r"斜率", "直线斜率"),
)


def _mentions(text: str, chapters: dict[str, str]) -> list[str]:
    key = re.sub(r"\s+", "", text)
    matches = []
    for name in chapters:
        token = re.sub(r"\s+", "", name)
        if not token or (name in _AMBIGUOUS and token != key):
            continue
        # "椭圆的方程" contains "圆的方程"; "三角函数值" contains "函数值".
        for hit in re.finditer(re.escape(token), key):
            matches.append((hit.start(), -len(token), 0, name))
    for pattern, name in _SHORT:
        for hit in re.finditer(pattern, key):
            matches.append((hit.start(), hit.start() - hit.end(), 1, name))
    end = 0
    ordered = {}
    for start, size, short, name in sorted(matches):
        if start < end:
            continue
        end = start - size
        ordered[name] = min(short, ordered.get(name, short))
    if ordered:
        return sorted(ordered, key=ordered.__getitem__)
    for pattern, name in _FALLBACK:
        if re.search(pattern, key):
            return [name]
    return []


def infer_topic(
    text: str, lookup: dict[str, dict], current: dict | None, *, saving: bool
) -> tuple[dict | None, str]:
    """Resolve before any model call. Never let an ambiguous save fall through."""
    chapters = {**_CHAPTER, **{name: topic["chapter"] for name, topic in lookup.items()}}
    names = _mentions(text, chapters)
    # A search alias is not permission to write into another chapter.
    if not saving and not any(name in text for name in names):
        match = find_method(text, chapters, current["name"] if current else "")
        if match:
            names = [match[0]]
    if saving:
        outside = next((name for name in names if name not in lookup), None)
        if outside:
            return current, (
                f"「{outside}」不在当前学习地图里，这次没有写入。"
                "请切换到高三总复习，或用“帮我把……记到……”指定地图中的知识点。"
            )
        if len({chapters[name] for name in names}) > 1:
            choices = "、".join(f"「{name}」" for name in names[:3])
            return current, (
                f"这句话提到了不同章节的{choices}，这次没有写入。"
                f"请指定一个归档位置，例如“帮我把……记到{names[0]}”。"
            )
    return next((lookup[name] for name in names if name in lookup), current), ""


def explicit_target(
    destination: str, text: str, lookup: dict[str, dict], current: dict | None
) -> dict | None:
    key = re.sub(r"\s+", "", destination)
    for name, topic in lookup.items():
        if re.sub(r"\s+", "", name) == key:
            return topic
    members = {
        name: topic for name, topic in lookup.items() if re.sub(r"\s+", "", topic["chapter"]) == key
    }
    if len(members) == 1:
        return next(iter(members.values()))
    if members:
        fallback = current if current in members.values() else None
        return infer_topic(text, members, fallback, saving=False)[0]
    for pattern, name in _SHORT:
        if re.fullmatch(pattern, key):
            return lookup.get(name)
    return None
