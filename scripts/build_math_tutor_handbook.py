"""Build the standalone Chinese mathematics handbook from the course's original guides.

Run from a checkout with the Python web dependencies and web/node_modules installed:
    python scripts/build_math_tutor_handbook.py --output ../高中数学复习手册.html

The result works from file://. No personal data, textbook pages or exams are read.
"""

from __future__ import annotations

import argparse
from base64 import b64encode
from html import escape
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "scripts/resources/math_tutor_handbook.zh-CN.html"
DEMO = ROOT / "examples/math-tutor-opc/index.html"
KATEX = ROOT / "web/node_modules/katex"
DEFAULT = ROOT.parent / "高中数学复习手册.html"


def handbook_data() -> list[dict]:
    """Project just the static curriculum and worked examples, including offline answer keys."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from deeptutor.services.practice.exam_schema import CURRICULUM
    from deeptutor.services.practice.tutor_coach import numeric_answer
    from deeptutor.services.practice.tutor_guides import GUIDES
    from deeptutor.services.practice.tutor_lessons import lesson_for

    chapters = []
    seen = set()
    for book, number, chapter, names in CURRICULUM:
        topics = []
        for name in names.split():
            if name in seen or not GUIDES.get(name):
                raise ValueError(f"知识点重复或缺少讲解：{name}")
            seen.add(name)
            methods = []
            for guide in GUIDES[name]:
                if (
                    not guide.steps
                    or not guide.formulas
                    or numeric_answer(guide.check.answer) is None
                ):
                    raise ValueError(f"讲解或自测不完整：{name} · {guide.title}")
                methods.append({**guide._asdict(), "check": guide.check._asdict()})
            topics.append(
                {"name": name, "summary": lesson_for(name)["summary"], "methods": methods}
            )
        chapters.append({"book": book, "number": number, "title": chapter, "topics": topics})
    if set(GUIDES) != seen:
        raise ValueError(f"讲解没有对应章节：{set(GUIDES) - seen}")
    return chapters


def _math_css() -> str:
    """Keep one embedded WOFF2 per face, without fallback URLs to the local checkout."""
    dist = KATEX / "dist"
    css = (dist / "katex.min.css").read_text(encoding="utf-8")

    def embed(match: re.Match) -> str:
        data = b64encode((dist / "fonts" / match[1]).read_bytes()).decode("ascii")
        return f'src:url(data:font/woff2;base64,{data}) format("woff2")'

    css = re.sub(r"src:url\(fonts/([\w-]+\.woff2)\)[^;}]*", embed, css)
    if "data:font/woff2" not in css or re.search(r"url\((?!data:)", css):
        raise ValueError("KaTeX 字体未完全嵌入，请核对 web/package-lock.json 中的版本。")
    return css


def build_handbook() -> bytes:
    if not (KATEX / "dist/katex.min.js").is_file():
        raise FileNotFoundError("需要 KaTeX，请先运行 npm.cmd --prefix web ci --legacy-peer-deps")
    data = json.dumps(handbook_data(), ensure_ascii=False, separators=(",", ":"))
    template = TEMPLATE.read_text(encoding="utf-8")
    labs = re.findall(
        r"^// BEGIN OFFLINE MATH LABS$(.*?)^// END OFFLINE MATH LABS$",
        DEMO.read_text(encoding="utf-8"),
        re.M | re.S,
    )
    if len(labs) != 1 or "</script" in labs[0].lower():
        raise ValueError("缺少可独立嵌入的互动实验")
    parts = {
        "LABS": labs[0].strip(),
        "KATEX_CSS": _math_css(),
        "KATEX_JS": (KATEX / "dist/katex.min.js").read_text(encoding="utf-8"),
        "KATEX_LICENSE": escape((KATEX / "LICENSE").read_text(encoding="utf-8")),
        "COURSE": data.replace("<", r"\u003c"),
    }
    for key, value in parts.items():
        marker = f"@@{key}@@"
        if template.count(marker) != 1:
            raise ValueError(f"手册模板缺少或重复标记：{marker}")
        template = template.replace(marker, value)
    return template.encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT)
    parser.add_argument("--check", action="store_true", help="检查输出是否与当前课程一致，不写文件")
    args = parser.parse_args()
    page = build_handbook()
    if args.check:
        if not args.output.is_file() or args.output.read_bytes() != page:
            parser.error("复习手册缺失或与当前课程不同，请重新生成。")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(page)
    print(f"{args.output} ({len(page):,} bytes)")


if __name__ == "__main__":
    main()
