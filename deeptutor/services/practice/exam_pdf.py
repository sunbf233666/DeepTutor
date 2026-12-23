"""Split numbered Chinese mathematics papers in reading order, retaining the PDF artwork."""

from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO
import re
from threading import Lock

from PIL import Image, ImageOps
import pymupdf

# MuPDF's document objects cannot be used concurrently from different threads.
_pdf_lock = Lock()
_NUMBER = re.compile(r"^(?:[(（](\d{1,3})[)）]|(\d{1,3})(?:[.．、](?!\d)|$))")
_SECTION = re.compile(
    r"^[一二三四五六七八九十]+[、.．](单项选择|单选|多项选择|多选|选择|填空|解答|证明|计算)题"
)
_STOP = re.compile(r"^(?:参考答案|答案与解析|试题解析|答案解析|参考解答|第[一二三四]部分)")
_SCALE = 2.5


@dataclass
class Question:
    number: int
    kind: str
    regions: list[tuple] = field(default_factory=list)
    text: str = ""
    png: bytes = b""


def _columns(words, width):
    # A genuine gutter separates aligned question starts and is clear of text.
    starts = [w[0] for w in words if _NUMBER.match(w[4])]
    for count in (3, 2):
        step = width / count
        lefts = [
            min((x for x in starts if i * step <= x < (i + 0.32) * step), default=None)
            for i in range(count)
        ]
        if any(x is None for x in lefts):
            continue
        cuts = []
        for x in lefts[1:]:
            candidates = range(int(x - 0.18 * step), int(x - 3))
            # Score the width of the white gap, ignoring a spanning page title.
            body = [w for w in words if w[1] > 0 and w[2] - w[0] < step]

            def clearance(cut):
                return min((max(w[0] - cut, cut - w[2]) for w in body), default=0)

            cut = max(candidates, key=clearance)
            if clearance(cut) < 2:
                break
            cuts.append(cut)
        if len(cuts) == count - 1:
            return [0, *cuts, width]
    return [0, width]


def _break_y(ink, x0, x1, y):
    """Look above the number baseline for a gap, including raised fractions."""
    top = max(0, int((y - 13) * _SCALE))
    strip = ink.crop((int(x0 * _SCALE), top, int(x1 * _SCALE), int((y + 3) * _SCALE)))
    blank = [not strip.crop((0, i, strip.width, i + 1)).getbbox() for i in range(strip.height)]
    runs = list(re.finditer("1{2,}", "".join("1" if b else "0" for b in blank)))
    if not runs:
        return y
    gap = max(runs, key=lambda m: min(m.end() - m.start(), 14) - 0.35 * (len(blank) - m.end()))
    return (top + (gap.start() + gap.end()) / 2) / _SCALE


def _kind(label, line):
    if label in ("单选", "单项选择", "选择"):
        return "多选题" if "多项" in line else "单选题"
    if label.startswith("多"):
        return "多选题"
    return "填空题" if label == "填空" else "解答题"


def _extract(doc):
    questions = []
    current = None
    kind = ""
    expected = None
    style = None
    done = False
    parts = []
    total_pixels = 0

    def finish():
        if current is None:
            return
        if current.kind in ("填空题", "解答题") and all(
            re.search(rf"[(（]{letter}[)）]|{letter}[.．]", current.text) for letter in "ABCD"
        ):
            current.kind = "单选题"
        if not parts or len(current.text.strip()) < 3:
            raise ValueError(f"第 {current.number} 题缺少可读题干，请检查 PDF。")
        target_width = max(im.width for im in parts)
        canvas = Image.new("L", (target_width + 32, sum(im.height + 22 for im in parts) + 22), 255)
        offset = 22
        for part in parts:
            canvas.paste(part, (16, offset))
            offset += part.height + 22
        buffer = BytesIO()
        canvas.save(buffer, format="PNG")
        current.png = buffer.getvalue()
        questions.append(current)
        parts.clear()

    for page in doc:
        if done:
            break
        width, height = page.rect.width, page.rect.height
        total_pixels += width * height * _SCALE**2
        if (
            page.rotation
            or min(width, height) < 50
            or max(width, height) > 2200
            or total_pixels > 110_000_000
        ):
            raise ValueError("试卷页面过大或方向异常，请转正后按常规纸张大小导出。")
        words = page.get_text("words")
        if not words:
            if page.get_images():
                raise ValueError(f"第 {page.number + 1} 页缺少文字层，请先进行 OCR 识别。")
            continue
        pix = page.get_pixmap(matrix=pymupdf.Matrix(_SCALE, _SCALE), colorspace=pymupdf.csGRAY)
        image = Image.frombytes("L", (pix.width, pix.height), pix.samples)
        ink = ImageOps.invert(image)
        footer = [
            w[1]
            for w in words
            if w[1] > height * 0.925
            and re.fullmatch(r"第?\d+(?:页)?", w[4])
            and width * 0.36 < w[0] < width * 0.64
        ]
        end_y = min(footer) - 3 if footer else height * 0.98
        bounds = _columns(words, width)
        for x0, x1 in zip(bounds, bounds[1:]):
            column = [w for w in words if x0 <= w[0] < x1 and w[1] < end_y]
            if not column:
                continue
            margin = min(w[0] for w in column) + max(24, (x1 - x0) * 0.06)
            markers = []
            for x, y, _, _, word, *_ in sorted(column, key=lambda w: (w[1], w[0])):
                section = _SECTION.match(word)
                if section or _STOP.match(word):
                    line = "".join(w[4] for w in column if abs(w[1] - y) < 4)
                    markers.append((y, "section" if section else "stop", section, line))
                    continue
                match = _NUMBER.match(word)
                if match and x <= margin and y > height * 0.02:
                    if word.isdigit() and x > min(w[0] for w in column) + 7:
                        continue
                    markers.append((y, "number", match, word))
            top = 0
            for y, action, match, line in [*markers, (end_y, "end", None, "")]:
                if action == "number":
                    number = int(match[1] or match[2])
                    bracket = bool(match[1])
                    next_no = len(questions) + (2 if current else 1)
                    if not number or (style is not None and bracket != style):
                        continue
                    if number != next_no:
                        if number > next_no and not line.isdigit() and (kind or current):
                            raise ValueError(
                                f"题号不连续，预期第 {next_no} 题，识别到第 {number} 题。"
                            )
                        continue
                    if (
                        not kind
                        and not current
                        and any(
                            m[1] == "section" and m[0] > y and m[2][0].startswith("一")
                            for m in markers
                        )
                    ):
                        continue
                bottom = y if action == "end" else _break_y(ink, x0, x1, y)
                if current and bottom > top:
                    box = (
                        int(x0 * _SCALE),
                        int(top * _SCALE),
                        int(x1 * _SCALE),
                        int(bottom * _SCALE),
                    )
                    content = ink.crop(box).getbbox()
                    if content:
                        rect = pymupdf.Rect(x0, top, x1, bottom)
                        text = page.get_text(clip=rect).strip()
                        if text or content[3] - content[1] > 35:
                            current.text += text + "\n"
                            current.regions.append((page.number + 1, *rect))
                            parts.append(
                                image.crop(
                                    (box[0], box[1] + content[1], box[2], box[1] + content[3])
                                )
                            )
                top = bottom
                if action == "end":
                    continue
                finish()
                current = None
                if action == "stop":
                    if "部分" not in line:
                        done = True
                        break
                    continue
                if action == "section":
                    if expected is not None and len(questions) != expected:
                        raise ValueError("题量与卷面标注不一致，请检查题号和分栏。")
                    kind = _kind(match[1], line)
                    count = re.search(r"共(\d+)小题", line)
                    expected = len(questions) + int(count[1]) if count else None
                    continue
                style = bracket
                current = Question(number, kind or "解答题")
            if done:
                break
    finish()
    if not questions or (expected is not None and len(questions) != expected):
        raise ValueError("未能识别完整试卷，请使用题号从 1 连续排列、有文字层的 PDF。")
    return questions


def split_paper(data: bytes) -> list[Question]:
    if not data.startswith(b"%PDF-"):
        raise ValueError("请选择有效的 PDF 试卷。")
    with _pdf_lock:
        try:
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                if doc.needs_pass or not 1 <= len(doc) <= 30:
                    raise ValueError("请使用未加密、页数为 1 至 30 页的试卷。")
                return _extract(doc)
        except (pymupdf.FileDataError, RuntimeError) as exc:
            raise ValueError("PDF 无法读取，请检查文件是否完整。") from exc
