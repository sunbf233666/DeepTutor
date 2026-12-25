"""An offline self-contained rehearsal for fresh checkouts."""

from PIL import Image
import pytest

from deeptutor.services.practice.exam_pdf import split_paper
from deeptutor.services.practice.exam_topics import classify
from scripts import prepare_math_tutor_demo as demo


def test_panel_accepts_the_generated_paper_and_picture(tmp_path):
    root = tmp_path / "工作路径" / "DeepTutor"
    root.mkdir(parents=True)
    demo.prepare(root, windows=True)
    packet = root.parent / "教材资源" / "家教演示样卷"
    items = split_paper((packet / demo.PAPER).read_bytes())
    assert [(row.number, row.kind) for row in items] == [
        (1, "单选题"),
        (2, "单选题"),
        (3, "填空题"),
        (4, "解答题"),
    ]
    tags = [classify(q.text) for q in items]
    assert tags[0][:2] == ["等差数列", "前n项和"]
    assert tags[1][0] == "离心率" and "椭圆标准方程" in tags[1]
    assert tags[2][0] == "等比数列"
    assert tags[3][0] == "导数与单调性" and "导数运算" in tags[3]
    with Image.open(packet / demo.SOLUTION) as photo:
        assert photo.format == "JPEG" and photo.size == (1100, 495)
        assert not photo.getexif()
        photo.load()
    assert (packet / demo.MISTAKE).read_bytes() != (packet / demo.SOLUTION).read_bytes()
    with Image.open(packet / demo.MISTAKE) as photo:
        assert photo.format == "JPEG" and photo.size == (1100, 495)
        assert not photo.getexif()
        photo.load()
    for title, args in [
        ("启动数学家教", ""),
        ("比赛彩排", "--demo"),
        ("停止数学家教", "--stop"),
    ]:
        script = (root.parent / (title + ".cmd")).read_bytes()
        assert b"\r\n" in script
        flags = f" {args}" if args else ""
        assert f'call "%~dp0DeepTutor\\start_math_tutor.cmd"{flags} %*' in script.decode("ascii")
        assert b"--codex-provider" not in script
    card = root.parent / demo.GUIDE
    content = card.read_text("utf-8")
    assert "配置大模型 API" in content and "应用选择" in content
    assert content.count('type="button" data-copy') == 4
    assert "http://127.0.0.1:3785/learning/tutor?dt_workspace=" in content
    for resource in (demo.PAPER, demo.SOLUTION, demo.MISTAKE):
        assert f'href="教材资源/家教演示样卷/{resource}"' in content
    assert "<script src" not in content and "https://" not in content
    card.write_bytes(b"local guide")
    paper = packet / demo.PAPER
    paper.write_bytes(b"local edits")
    stop = root.parent / "停止数学家教.cmd"
    stop.write_bytes(b"local script")
    demo.prepare(root, windows=True)
    assert card.read_bytes() == b"local guide"
    assert paper.read_bytes() == b"local edits"
    assert stop.read_bytes() == b"local script"


def test_unexpected_checkout_names_do_not_become_command_syntax():
    with pytest.raises(ValueError):
        demo._shortcut("DeepTutor%ENV%", "--stop")
