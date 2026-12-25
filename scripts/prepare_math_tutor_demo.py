"""Prepare the rehearsal packet, standalone presenter card and Windows entry points.

Run with the checkout's .venv. Existing files are never truncated or updated.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re
import sys

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
PAPER = "2026（高二数学随堂小测）.pdf"
CROSS_PAPER = "2026（高中数学跨章节小测）.pdf"
SOLUTION = "第一题示例解答.jpg"
MISTAKE = "第一题待订正.jpg"
GUIDE = "比赛演示卡.html"
GUIDE_TEMPLATE = ROOT / "scripts" / "resources" / "math_tutor_demo.zh-CN.html"


def make_paper() -> bytes:
    buffer = BytesIO()
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    c = canvas.Canvas(buffer, pagesize=A4, invariant=1)
    c.setTitle("高二数学随堂小测")
    c.setAuthor("DeepTutor")

    def line(x, y, txt, size=13, color="#183a32", font="STSong-Light"):
        c.setFillColor(HexColor(color))
        c.setFont(font, size)
        c.drawString(x, 842 - y, txt)

    def bar(y):
        c.setStrokeColor(HexColor("#bccfc4"))
        c.line(46, 842 - y, 548, 842 - y)

    line(46, 58, "DeepTutor   /   2026", 12, "#14715e", "Helvetica-Bold")
    line(46, 100, "高二数学随堂小测", 26)
    line(46, 132, "原创练习     ·     共四题     ·     建议用时  12  分钟", 12, "#587269")
    bar(152)
    line(46, 191, "一、单项选择题", 16, "#14715e")
    line(46, 228, "1. 已知等差数列的首项为 4，公差为 2，则前 6 项和为（      ）。")
    line(
        65,
        262,
        "A.  48                 B.  50                 C.  54                 D.  60",
        12,
        font="Helvetica",
    )
    line(46, 335, "2. 已知椭圆的长半轴长为 5，短半轴长为 3，则该椭圆的离心率为（      ）。")
    line(
        65,
        369,
        "A.  3/5                B.  4/5                C.  5/4                D.  5/3",
        12,
        font="Helvetica",
    )
    line(46, 453, "二、填空题", 16, "#14715e")
    line(46, 490, "3. 已知等比数列的首项为 3，公比为 2，则第 5 项为 __________ 。")
    line(46, 587, "三、解答题", 16, "#14715e")
    line(46, 624, "4. 已知函数 f(x) = x^3 - 3x，请用导数研究它的单调性。")
    c.showPage()
    c.save()
    return buffer.getvalue()


def make_cross_paper() -> bytes:
    """One text-layer page for the ten cross-topic local correction examples."""
    questions = (
        "已知向量 a=(2,3)，b=(4,5)，则向量 a 与 b 的数量积为 ______。",
        "已知二次函数 f(x)=2x^2+3x+1，则 f(4)=______。",
        "已知复数 z=5+12i，则该复数的模为 ______。",
        "已知三棱锥的底面积为 18，高为 7，则该三棱锥的体积为 ______。",
        "甲组 12 人的平均分为 70，乙组 8 人的平均分为 85，则两组全部成绩的平均数为 ______。",
        "从 8 名不同的学生中选出 3 人组成小组，不计顺序，选法总数为 ______。",
        "从 7 名不同的学生中选出 3 人排成一列，排列总数为 ______。",
        "已知函数 f(x)=3x^2+2x+5，则在 x=4 处的导数为 ______。",
        "在 40 个等可能的结果中，仅甲发生的有 15 个，甲乙同时发生的有 9 个，\n"
        "则甲发生时乙发生的条件概率为 ______。",
        "已知一组数据为 1，3，5，7，则这组数据的方差为 ______。",
    )
    buffer = BytesIO()
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    c = canvas.Canvas(buffer, pagesize=A4, invariant=1)
    c.setTitle("高中数学跨章节小测")
    c.setAuthor("DeepTutor")
    width, height = A4
    left, right = 46, width - 46
    c.setFillColor(HexColor("#14715e"))
    c.setFont("Helvetica-Bold", 12)
    c.drawString(left, height - 55, "DeepTutor   /   2026")
    c.setFillColor(HexColor("#183a32"))
    c.setFont("STSong-Light", 26)
    c.drawString(left, height - 96, "高中数学跨章节小测")
    c.setFillColor(HexColor("#587269"))
    c.setFont("STSong-Light", 12)
    c.drawRightString(right, height - 94, "原创练习     ·     建议用时  15  分钟")
    c.setStrokeColor(HexColor("#bccfc4"))
    c.line(left, height - 116, right, height - 116)
    c.setFillColor(HexColor("#14715e"))
    c.setFont("STSong-Light", 16)
    c.drawString(left, height - 148, f"一、填空题（共{len(questions)}小题）")
    c.setFillColor(HexColor("#183a32"))
    c.setFont("STSong-Light", 12.5)
    y = height - 184
    for number, question in enumerate(questions, 1):
        first, *rest = question.splitlines()
        c.drawString(left, y, f"{number}.  {first}")
        for line in rest:
            y -= 21
            c.drawString(left + 16, y, line)
        y -= 62
    c.showPage()
    c.save()
    return buffer.getvalue()


def make_solution(*, mistaken: bool = False) -> bytes:
    photo = Image.new("RGB", (1100, 495), "#fffdf8")
    draw = ImageDraw.Draw(photo)
    for y in range(65, 490, 82):
        draw.line((24, y + 26, 1070, y + 26), fill="#deeadf", width=2)
    try:
        font = ImageFont.truetype("arial.ttf", 45)
    except OSError:
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", 45)
        except OSError:
            font = ImageFont.load_default()
    lines = (
        ("a1 = 4,   d = 2", "a6 = 4 + 6 x 2 = 16", "S6 = 6 x (4 + 16) / 2", "     = 60", "D")
        if mistaken
        else (
            "a1 = 4,   d = 2",
            "a6 = 4 + (6 - 1) x 2 = 14",
            "S6 = 6 x (4 + 14) / 2",
            "     = 54",
            "C",
        )
    )
    for y, line in enumerate(lines):
        draw.text((60, 32 + y * 82), line, font=font, fill="#153a43")
    buffer = BytesIO()
    photo.save(buffer, format="JPEG", quality=94)
    return buffer.getvalue()


def _new(path: Path, data: bytes) -> None:
    try:
        with path.open("xb") as target:
            target.write(data)
        print("已创建", path)
    except FileExistsError:
        print("保留已有文件", path)


def _shortcut(folder: str, options: str) -> bytes:
    # Keep CMD source ASCII and resolve the full parent via %~dp0 so that
    # non-ASCII paths work regardless of the active Windows code page.
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._ -]*", folder):
        raise ValueError("请使用源代码目录内的 start_math_tutor.cmd。")
    flags = f" {options}" if options else ""
    lines = [
        "@echo off",
        "setlocal EnableExtensions DisableDelayedExpansion",
        f'call "%~dp0{folder}\\start_math_tutor.cmd"{flags} %*',
        'set "RESULT=%ERRORLEVEL%"',
        'if not "%RESULT%"=="0" if "%~1"=="" pause',
        "exit /b %RESULT%",
    ]
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def prepare(root: Path, *, windows: bool) -> None:
    resources = root.parent / "教材资源" / "家教演示样卷"
    if resources.resolve() != resources:
        raise ValueError("样卷目录使用了链接，请选择本地文件夹。")
    resources.mkdir(exist_ok=True, parents=True)
    _new(resources / PAPER, make_paper())
    _new(resources / CROSS_PAPER, make_cross_paper())
    _new(resources / SOLUTION, make_solution())
    _new(resources / MISTAKE, make_solution(mistaken=True))
    _new(root.parent / GUIDE, GUIDE_TEMPLATE.read_bytes())
    if windows:
        for title, args in (
            ("启动数学家教", ""),
            ("比赛彩排", "--demo"),
            ("停止数学家教", "--stop"),
        ):
            _new(root.parent / (title + ".cmd"), _shortcut(root.name, args))


if __name__ == "__main__":
    try:
        prepare(ROOT, windows=sys.platform == "win32")
    except (ValueError, OSError) as error:
        raise SystemExit(str(error)) from None
