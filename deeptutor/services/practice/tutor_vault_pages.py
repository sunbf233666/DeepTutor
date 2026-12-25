"""Obsidian-native study pages. Interactive maths runs on the linked tutor page."""

from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import html
import json
from pathlib import PureWindowsPath
import re
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

import yaml

from .tutor_guides import GUIDES

ENTRY = "00 数学学习地图.md"
CANVAS = "数学学习画布.canvas"
NOTES = "\n## 我的补充\n"


def label(text: str) -> str:
    """Keep one portable filename component, also safe inside a wikilink."""
    if (
        not text
        or len(text) > 80
        or text.startswith(".")
        or text != text.strip().rstrip(".")
        or re.search(r'[\x00-\x1f<>:"/\\|?*#^[\]]', text)
        or PureWindowsPath(text).is_reserved()
    ):
        raise ValueError("教材、章节和知识点名称不能为空或含有路径及双链特殊字符。")
    return text


def _plain(text: str) -> str:
    """Render app-authored strings as text, not as HTML or image embeds."""
    return re.sub(r"([\\*_\[\]!\x60])", r"\\\1", html.escape(" ".join(text.split()), quote=False))


def _link(url: str, name: str = "", practice: bool = False, question: int | None = None) -> str:
    parts = urlsplit(url)
    if (
        parts.scheme not in {"https", "http"}
        or not parts.hostname
        or parts.username is not None
        or re.search(r'[\s\\<>()"]', parts.netloc)
    ):
        raise ValueError("请使用有效的 DeepTutor HTTP 或 HTTPS 地址。")
    pairs = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k not in {"topic", "practice", "question"}
    ]
    if name:
        pairs.append(("topic", name))
    if practice:
        pairs.append(("practice", "1"))
    if question is not None:
        pairs.append(("question", str(question)))
    return urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            quote(parts.path, safe="/%"),
            urlencode(pairs, quote_via=quote),
            quote(parts.fragment, safe="/%"),
        )
    )


def _frontmatter(tag: str, **fields) -> str:
    data = yaml.safe_dump({"tags": ["数学", tag], **fields}, allow_unicode=True, sort_keys=False)
    return f"---\n{data}---\n"


def _progress(topic: dict) -> str:
    score = topic["mastery"]
    return "待测" if score is None else f"{score}%"


def _wiki(name: str) -> str:
    return f"[[知识点/{name}|{name}]]"


def _practice(topic: dict, url: str) -> str:
    if not topic["count"]:
        return "暂未收录练习"
    return f"[练一练 · {topic['count']} 题]({_link(url, topic['name'], True)})"


def _excerpt(value: str, limit: int) -> str:
    """One line of inert text for uploaded titles and generated feedback."""
    text = "".join(c for c in " ".join(value.split()) if c.isprintable())
    if len(text) > limit:
        text = text[:limit].rstrip() + "…"
    # Bare domains and protocol handlers may become links even after a
    # Markdown engine decodes entities. Use fullwidth separators for them.
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", "．", text.replace(":", "：").replace("@", "＠"))
    return re.sub(r"[&<>\\*_\[\]!\x60#|^~$%=+./{}-]", lambda m: f"&#{ord(m[0])};", text)


def _mistake_line(item: dict, url: str, *, show_topic: bool) -> str:
    name = item["topic"]
    link = _link(url, name, practice=True, question=item["id"])
    title = _excerpt(item["title"], 64) or "回到原题"
    summary = _excerpt(item["feedback"], 100)
    topic = f"{_wiki(name)}　·　" if show_topic else ""
    line = f"- {topic}[{title}]({link})　·　失分 {item['misses']} 次"
    verification = item.get("verification")
    if verification:
        step = verification["stage"]
        status = {
            "repair": "关键步待订正",
            "transfer": "关键步已订正，待换题",
            "reteach": "换题未通过，补讲后再测",
            "review": "需补学，未通过换题",
            "passed": "已通过换题" if verification["origin"] != "topic" else "已完成同知识点自测",
        }[step]
        method = _excerpt(verification["method"], 70)
        line += f"\n  - {method} · {status} · 原题步骤失误 {verification['repair_errors']} 次，换题失误 {verification['transfer_errors']} 次"
    return line + (f"\n  - {summary}" if summary else "")


def _mistake_sections(overview: list[str], profile: dict, topics: list[dict], url: str) -> dict:
    """Use the store's recency order. The per-topic limit is independent of the map."""
    active = {topic["name"] for topic in topics}
    recent = []
    pending = defaultdict(list)
    for item in profile.get("mistakes") or ():
        if (
            type(item.get("id")) is not int
            or not item["id"]
            or item.get("topic") not in active
            or type(item.get("misses")) is not int
            or item["misses"] < 1
        ):
            continue
        if len(recent) < 10:
            recent.append(item)
        name = item["topic"]
        if not item["corrected"] and len(pending[name]) < 3:
            pending[name].append(_mistake_line(item, url, show_topic=False))
    if recent:
        overview.append("## 错题回顾")
        for corrected, heading in ((False, "待订正"), (True, "已订正")):
            lines = [
                _mistake_line(item, url, show_topic=True)
                for item in recent
                if item["corrected"] == corrected
            ]
            if lines:
                overview.append(f"### {heading}\n\n" + "\n".join(lines))
    return pending


def _worked_examples(name: str) -> list[str]:
    """Only repository-authored maths may use raw Obsidian LaTeX and callouts."""
    methods = GUIDES.get(name, ())
    if not methods:
        return []
    parts = ["## 解题方法与自测"]
    for method in methods:
        lines = [
            "### " + method.title,
            method.cue,
            "\n".join(f"- {formula}" for formula in method.formulas),
            "**例题**　" + method.problem,
            "\n".join(f"{i}. {s}" for i, s in enumerate(method.steps, 1)),
            "> [!warning] 易错点\n> " + method.trap,
            "**独立试一题**　" + method.check.prompt,
            "> [!success]- 做完再展开核对\n> " + method.check.why,
        ]
        parts.extend(lines)
    return parts


def _topic_page(
    topic: dict, chapter_link: str, neighbors: list[str], url: str, pending: list[str]
) -> str:
    name = topic["name"]
    card = topic["lesson"]
    intro = _frontmatter(
        "知识点",
        册次=topic["book"],
        章节=topic["chapter"],
        掌握度=topic["mastery"],
        已评次数=topic["attempts"],
        可练题数=topic["count"],
    )
    action = "打开互动实验" if card.get("lab") else "打开学习卡"
    sections = [
        f"{intro}# {name}",
        f"[[{ENTRY[:-3]}|学习地图]]  /  {chapter_link}",
        f"**掌握度 {_progress(topic)}**　·　已评 {topic['attempts']} 次",
        f"[{action}]({_link(url, name)})　·　{_practice(topic, url)}",
        _plain(card.get("summary") or ""),
    ]
    for key, kind, title in (
        ("formula", "note", "公式与条件"),
        ("example", "example", "试试看"),
        ("pitfall", "warning", "容易错在哪"),
    ):
        if card.get(key):
            sections.append(f"> [!{kind}] {title}\n> {_plain(card[key])}")
    sections.extend(_worked_examples(name))
    if neighbors:
        sections.append("相邻知识点　" + "　·　".join(neighbors))
    if pending:
        sections.append("## 错题回顾\n\n### 待订正\n\n" + "\n".join(pending))
    sections.append(
        "> [!tip] 在下方「我的补充」中记录思路。回到 DeepTutor 读取笔记即可同步这一节。"
    )
    return "\n\n".join(sections) + "\n" + NOTES + "\n" + (topic.get("note") or "") + "\n"


def _canvas(books: dict[str, list[str]]) -> str:
    """JSON Canvas 1.0 uses live file cards so new scores do not reset the layout."""
    nodes, edges = [], []
    y = 0
    for book, files in books.items():
        group = sha256(book.encode()).hexdigest()[:16]
        nodes.append(
            dict(
                type="group",
                id=group,
                label=book,
                x=0,
                y=y,
                width=424 * len(files) + 16,
                height=410,
                color="#168977",
            )
        )
        previous = None
        for i, path in enumerate(files):
            node_id = sha256(path.encode()).hexdigest()[:16]
            nodes.append(
                dict(
                    type="file",
                    id=node_id,
                    file=path,
                    x=32 + 424 * i,
                    y=y + 30,
                    width=376,
                    height=350,
                )
            )
            if previous:
                edges.append(
                    dict(
                        id=sha256((previous + node_id).encode()).hexdigest()[:16],
                        fromNode=previous,
                        toNode=node_id,
                        fromSide="right",
                        toSide="left",
                        color="#168977",
                    )
                )
            previous = node_id
        y += 510
    return json.dumps({"nodes": nodes, "edges": edges}, ensure_ascii=False, indent=2) + "\n"


def study_pages(profile: dict, topics: list[dict], app_url: str) -> dict[str, str]:
    """Return deterministic relative filenames and their UTF-8 text."""
    chapters = defaultdict(list)
    seen = set()
    for topic in topics:
        key = label(topic["name"]).casefold()
        if key in seen:
            raise ValueError("知识点名称重复，无法为每个知识点生成独立笔记。")
        seen.add(key)
        chapters[label(topic["book"]), label(topic["chapter"])].append(topic)
    ready = [t for t in topics if t["mastery"] is not None]
    overview = [
        _frontmatter("学习地图", 年级=profile["grade"]) + f"# {_plain(profile['grade'])}数学",
        f"共 {len(chapters)} 章 · {len(topics)} 个知识点 · {len(ready)} 个已有掌握度记录",
        f"[[{CANVAS}|打开学习画布]]　·　[回到 DeepTutor]({_link(app_url)})",
    ]
    if profile.get("goal"):
        overview.append(f"> [!goal] 学习目标\n> {_plain(profile['goal'])}")
    review = sorted((t for t in ready if t["count"]), key=lambda t: t["mastery"])[:3]
    if review:
        overview.append("## 按掌握度从低到高复习")
        overview.extend(
            f"- {_wiki(t['name'])}　{_progress(t)}　·　{_practice(t, app_url)}" for t in review
        )
    pending = _mistake_sections(overview, profile, topics, app_url)
    overview.append(
        "> [!tip] 使用方法\n"
        "> 在「知识点」页末记录自己的方法，再从 DeepTutor 读取笔记。"
        "其余部分由学习记录更新。双击画布卡片可打开章节，互动实验和练习需要连接 DeepTutor。"
    )
    files: dict[str, str] = {}
    books = defaultdict(list)
    for (book, chapter), items in chapters.items():
        if book not in books:
            overview.append(f"## {book}")
        ref = f"章节/{label(f'{book} · {chapter}')}"
        chapter_link = f"[[{ref}|{chapter}]]"
        books[book].append(ref + ".md")
        done = sum(t["mastery"] is not None for t in items)
        overview.append(f"- {chapter_link}　·　已测 {done} / {len(items)}")
        lines = [
            _frontmatter("章节", 册次=book) + f"# {chapter}",
            f"[[{ENTRY[:-3]}|学习地图]]　·　{book}　·　已测 {done} / {len(items)}",
        ]
        for i, topic in enumerate(items):
            name = topic["name"]
            lines.append(f"- {_wiki(name)}　{_progress(topic)}　·　{_practice(topic, app_url)}")
            neighbors = [_wiki(items[j]["name"]) for j in (i - 1, i + 1) if 0 <= j < len(items)]
            files[f"知识点/{name}.md"] = _topic_page(
                topic, chapter_link, neighbors, app_url, pending[name]
            )
        files[ref + ".md"] = "\n\n".join(lines) + "\n"
    files[ENTRY] = "\n\n".join(overview) + "\n"
    files[CANVAS] = _canvas(books)
    return files
