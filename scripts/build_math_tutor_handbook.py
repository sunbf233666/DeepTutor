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
MISTAKES = ROOT / "scripts/resources/math_tutor_errors.zh-CN.json"
# Preserve the thirteen existing exercises and their stored browser indices.
# These seven bank questions are already present in that set.
SPECIAL = {
    "等差数列": "seq",
    "数列求和": "sum",
    "椭圆标准方程": "ellipse",
    "离心率": "ecc",
    "导数运算": "derivative",
    "函数单调性": "mono",
}
REPRESENTED = {-1, -2, -7, -8, -49, -214, -275}


def handbook_data() -> list[dict]:
    """Project just the static curriculum and worked examples, including offline answer keys."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from deeptutor.services.practice.exam_schema import CURRICULUM
    from deeptutor.services.practice.tutor_coach import numeric_answer
    from deeptutor.services.practice.tutor_guides import GUIDES
    from deeptutor.services.practice.tutor_lessons import lesson_for
    from deeptutor.services.practice.tutor_method_drills import LINKS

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
                heading = guide.title.partition(" · ")[0]
                methods.append(
                    {
                        **guide._asdict(),
                        "check": guide.check._asdict(),
                        "drill": LINKS.get(name, {}).get(heading),
                    }
                )
            topics.append(
                {"name": name, "summary": lesson_for(name)["summary"], "methods": methods}
            )
        chapters.append({"book": book, "number": number, "title": chapter, "topics": topics})
    if set(GUIDES) != seen:
        raise ValueError(f"讲解没有对应章节：{set(GUIDES) - seen}")
    return chapters


def experience_data() -> dict:
    """Build from original, locally authored drills only. Never touch a student's bank."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from deeptutor.services.practice import tutor_challenges
    from deeptutor.services.practice.exam_schema import CURRICULUM
    from deeptutor.services.practice.tutor_coach import numeric_answer
    from deeptutor.services.practice.tutor_drills import drills
    from deeptutor.services.practice.tutor_guides import GUIDES
    from deeptutor.services.practice.tutor_lessons import lesson_for
    from deeptutor.services.practice.tutor_mandatory_drills import mandatory_drills
    from deeptutor.services.practice.tutor_method_drills import LINKS, method_drills
    from deeptutor.services.practice.tutor_repairs_advanced import REPAIRS as advanced
    from deeptutor.services.practice.tutor_repairs_core import REPAIRS as core
    from deeptutor.services.practice.tutor_repairs_focus import REPAIRS as focus
    from deeptutor.services.practice.tutor_repairs_focus import WORKINGS as existing
    from deeptutor.services.practice.tutor_review_drills import review_drills
    from deeptutor.services.practice.tutor_workings_advanced import WORKINGS as elective
    from deeptutor.services.practice.tutor_workings_core import WORKINGS as required
    from deeptutor.services.practice.tutor_workings_reviewed import WORKINGS as extra

    all_questions = (*drills(), *mandatory_drills(), *review_drills(), *method_drills())
    plans = {**advanced, **core, **focus, **tutor_challenges.REPAIRS}
    workings = {**elective, **required, **existing, **extra, **tutor_challenges.WORKINGS}
    examples = json.loads(MISTAKES.read_text(encoding="utf-8"))
    examples.update({str(k): v for k, v in tutor_challenges.SAMPLES.items()})
    seen = {q["id"] for q in all_questions}
    if (
        len(seen) != len(all_questions)
        or seen != set(plans)
        or set(map(int, examples)) != seen - REPRESENTED
    ):
        raise ValueError("练习编号、示例错式与订正计划未对齐")
    topics = []
    for book, _, chapter, names in CURRICULUM:
        for name in names.split():
            questions = []
            own = [q for q in all_questions if q["tags"][0] == name]
            for q in own:
                qid = q["id"]
                if qid in REPRESENTED:
                    continue
                plan = plans[qid]
                labels, answers = workings[qid]
                if isinstance(labels, str):
                    labels = (labels,) * len(answers)
                tasks = []
                for v, label, key in zip(plan.variants, labels, answers, strict=True):
                    if not label or numeric_answer(key) is None or numeric_answer(v.answer) is None:
                        raise ValueError(f"无效变式 {qid}")
                    tasks.append([v.prompt, label, key, v.answer, v.why])
                questions.append(
                    {
                        "id": qid,
                        "name": q["title"],
                        "text": q["text"],
                        "options": q["options"],
                        "answer": q["answer"],
                        "why": q["explanation"],
                        "sample": examples[str(qid)],
                        "method": plan.method,
                        "step": plan.step.prompt,
                        "key": plan.step.answer,
                        "hint": plan.hint,
                        "reteach": plan.reteach,
                        "variants": tasks,
                    }
                )
            if not own or not (questions or name in SPECIAL):
                raise ValueError(f"没有配套练习 {name}")
            lesson = lesson_for(name)
            topics.append(
                {
                    "name": name,
                    "chapter": chapter,
                    "book": book,
                    "questions": questions,
                    "id": SPECIAL.get(name, f"p{abs(own[0]['id'])}"),
                    "summary": lesson["summary"],
                    "tip": lesson["pitfall"],
                    "formula": lesson["formula"],
                    "example": lesson["example"],
                    "examples": [
                        [
                            g.title,
                            [g.cue, *g.formulas],
                            g.problem,
                            [*g.steps, g.trap],
                            list(g.aliases),
                            LINKS.get(name, {}).get(g.title.partition(" · ")[0]),
                        ]
                        for g in GUIDES[name]
                    ],
                }
            )
    return {"topics": topics, "methods": sum(len(t["examples"]) for t in topics)}


def build_experience() -> bytes:
    """Ship one self-contained exercise page with embedded KaTeX and original data."""
    demo = DEMO.read_text(encoding="utf-8")
    data = json.dumps(experience_data(), ensure_ascii=False, separators=(",", ":"))
    assets = [
        "<style>" + _math_css() + "</style>",
        "<script>" + (KATEX / "dist/katex.min.js").read_text(encoding="utf-8") + "</script>",
        '<script id="offline-course" type="application/json">'
        + data.replace("<", r"\u003c")
        + "</script>",
        '<template id="math-license"><pre>'
        + escape((KATEX / "LICENSE").read_text(encoding="utf-8"))
        + "</pre></template>",
    ]
    marker = "<!-- OFFLINE COURSE -->"
    if demo.count(marker) != 1:
        raise ValueError("离线体验页缺少课程插入点")
    return demo.replace(marker, "\n".join(assets)).encode("utf-8")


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
    parser.add_argument("--demo-output", type=Path, help="另生成完整的离线练习页")
    parser.add_argument("--check", action="store_true", help="检查输出是否与当前课程一致，不写文件")
    args = parser.parse_args()
    outputs = [(args.output, build_handbook())]
    if args.demo_output:
        if args.demo_output.resolve() == args.output.resolve():
            parser.error("体验页和手册需要不同的输出路径。")
        outputs.append((args.demo_output, build_experience()))
    for path, page in outputs:
        if args.check:
            if not path.is_file() or path.read_bytes() != page:
                parser.error(f"{path} 缺失或与当前课程不同，请重新生成。")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(page)
        print(f"{path} ({len(page):,} bytes)")


if __name__ == "__main__":
    main()
