"""Temporary learner vaults only. Exercise the actual Obsidian note tools."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import re
import sys
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

import pytest

from deeptutor.capabilities.obsidian import vault as native
from deeptutor.services.practice import tutor_vault as vault
from deeptutor.services.practice.exam_schema import CURRICULUM

APP = "http://127.0.0.1:3785/learning/tutor?dt_workspace=&view=tutor&topic=old&practice=1#start"
PROFILE = {"grade": "高二", "goal": "掌握等差数列"}


def topic(name, **kwargs):
    return {
        "name": name,
        "book": "选择性必修第二册",
        "chapter": "数列",
        "mastery": None,
        "attempts": 0,
        "count": 3,
        "note": "",
        "lesson": {
            "summary": "相邻两项的差相等。",
            "formula": "aₙ = a₁ + (n−1)d",
            "example": "首项 1，公差 2，第二项为 3。",
            "pitfall": "先确认首项下标。",
            "lab": "progressions",
        },
        **kwargs,
    }


def export(root, topics):
    return vault.export_vault(root, PROFILE, topics, APP)


def test_native_navigation_learning_links_and_canvas(tmp_path):
    topics = [
        topic("等差数列", mastery=45, attempts=1, note="写出递推式"),
        topic("前n项和", count=0),
        topic("切线方程", chapter="一元函数的导数及其应用"),
    ]
    result = export(tmp_path, topics)
    assert result["count"] == 3 and not result["conflicts"] and not result["skipped"]
    assert result["path"] == str(tmp_path)
    assert vault.read_notes(tmp_path, topics) == {}
    home = native.read_note(tmp_path, result["entry"])
    assert "共 2 章 · 3 个知识点 · 1 个已有掌握度记录" in home["body"]
    assert "掌握等差数列" in home["body"]
    first = native.read_note(tmp_path, "等差数列")
    assert first["frontmatter"]["掌握度"] == 45
    assert first["frontmatter"]["已评次数"] == 1
    assert "先确认首项下标" in first["body"] and "写出递推式" in first["body"]
    assert "待测" in native.read_note(tmp_path, "前n项和")["body"]
    assert "暂未收录练习" in native.read_note(tmp_path, "前n项和")["body"]
    assert "知识点/前n项和" in native.outgoing_links(tmp_path, "等差数列")
    assert "章节/选择性必修第二册 · 数列.md" in {
        row["path"] for row in native.backlinks(tmp_path, "等差数列")
    }
    links = re.findall(r"\]\((https?://[^)]+)\)", first["body"])
    assert len(links) == 2
    for index, url in enumerate(links):
        parts = urlsplit(url)
        assert parts.fragment == "start"
        query = parse_qs(parts.query, keep_blank_values=True)
        assert query["dt_workspace"] == [""] and query["view"] == ["tutor"]
        assert query["topic"] == ["等差数列"]
        assert query.get("practice") == (["1"] if index else None)
    canvas = json.loads((tmp_path / result["canvas"]).read_text("utf-8"))
    cards = {n["id"]: n["file"] for n in canvas["nodes"] if n["type"] == "file"}
    assert len(cards) == 2 and len(canvas["edges"]) == 1
    assert all((tmp_path / f).is_file() for f in cards.values())
    assert {canvas["edges"][0][side] for side in ("fromNode", "toNode")} == set(cards)


def test_student_edits_native_append_and_acknowledge(tmp_path):
    topics = [topic("递推数列", note="原来思路")]
    export(tmp_path, topics)
    path = tmp_path / "知识点/递推数列.md"
    native.append_note(tmp_path, "递推数列", "补充 [[等差数列]]")
    before = path.read_bytes()
    result = export(tmp_path, topics)
    assert result["skipped"] == ["知识点/递推数列.md"] and result["conflicts"] == []
    assert path.read_bytes() == before
    with pytest.raises(ValueError, match="未同步"):
        vault.zip_vault(tmp_path)
    changes = vault.read_notes(tmp_path, topics)
    assert changes == {"递推数列": "原来思路\n补充 [[等差数列]]"}
    topics[0]["note"] = changes["递推数列"]
    assert not export(tmp_path, topics)["skipped"]
    assert vault.read_notes(tmp_path, topics) == {}
    path.write_text(path.read_text("utf-8").split(vault.NOTES)[0] + vault.NOTES, encoding="utf8")
    assert vault.read_notes(tmp_path, topics) == {"递推数列": ""}
    path.unlink()
    assert vault.read_notes(tmp_path, topics) == {}


def test_concurrent_app_changes_and_overlapping_edits(tmp_path):
    topics = [topic("前n项和", note="基线")]
    export(tmp_path, topics)
    path = tmp_path / "知识点/前n项和.md"
    topics[0]["note"] = "只改了网页"
    assert vault.read_notes(tmp_path, topics) == {}
    export(tmp_path, topics)
    assert "只改了网页" in path.read_text("utf8")
    native.append_note(tmp_path, "前n项和", "来自 Obsidian")
    topics[0]["note"] = "网页第二次修改"
    with pytest.raises(ValueError, match="两端"):
        vault.read_notes(tmp_path, topics)
    result = export(tmp_path, topics)
    assert result["conflicts"] == ["知识点/前n项和.md"]
    assert "来自 Obsidian" in path.read_text("utf8")
    topics[0]["note"] = "只改了网页\n来自 Obsidian"
    assert not export(tmp_path, topics)["conflicts"]
    assert vault.read_notes(tmp_path, topics) == {}


def test_repeated_exports_do_not_churn_untouched_pages(tmp_path):
    topics = [topic("数列通项"), topic("等差数列")]
    export(tmp_path, topics)

    def mtimes():
        return {p.name: p.stat().st_mtime_ns for p in tmp_path.rglob("*") if p.is_file()}

    initial = mtimes()
    export(tmp_path, topics)
    assert mtimes() == initial
    topics[0].update(mastery=80, attempts=5)
    export(tmp_path, topics)
    updated = mtimes()
    for unchanged in ("等差数列.md", vault.CANVAS):
        assert updated[unchanged] == initial[unchanged]
    assert native.read_note(tmp_path, "数列通项")["frontmatter"]["掌握度"] == 80


def test_protect_generated_regions_and_independent_files(tmp_path):
    topics = [topic("等差数列")]
    export(tmp_path, topics)
    path = tmp_path / "知识点/等差数列.md"
    changed = path.read_text("utf8").replace("相邻两项的差相等。", "学生自写的说明。")
    path.write_text(changed, encoding="utf-8")
    result = export(tmp_path, topics)
    assert result["conflicts"] == ["知识点/等差数列.md"]
    assert path.read_text("utf-8") == changed
    path.write_text(changed + "另一篇笔记", encoding="utf-8")
    with pytest.raises(ValueError, match="生成区域"):
        vault.read_notes(tmp_path, topics)
    path.write_text("删掉了最后的标题", encoding="utf-8")
    with pytest.raises(ValueError, match="我的补充"):
        vault.read_notes(tmp_path, topics)
    path.write_text(changed + "过" * 4001, encoding="utf-8")
    with pytest.raises(ValueError, match="4000"):
        vault.read_notes(tmp_path, topics)
    assert export(tmp_path, topics)["conflicts"] == ["知识点/等差数列.md"]


def test_moving_canvas_cards_preserves_layout_and_disallows_extra_files(tmp_path):
    topics = [topic("等差数列")]
    export(tmp_path, topics)
    path = tmp_path / vault.CANVAS
    custom = json.loads(path.read_text("utf-8"))
    custom["nodes"][-1].update(x=145, y=-40, width=450, height=390)
    text = json.dumps(custom)
    path.write_text(text, encoding="utf-8")
    topics[0].update(mastery=82, attempts=4)
    result = export(tmp_path, topics)
    assert not result["conflicts"]
    assert path.read_text("utf-8") == text
    with ZipFile(BytesIO(vault.zip_vault(tmp_path))) as archive:
        assert json.loads(archive.read(vault.CANVAS)) == custom
    custom["nodes"][-1]["file"] = "个人文件.md"
    path.write_text(json.dumps(custom), encoding="utf-8")
    result = export(tmp_path, topics)
    assert result["conflicts"] == [vault.CANVAS]
    assert json.loads(path.read_text("utf-8")) == custom


def test_normalizes_windows_line_endings(tmp_path):
    topics = [topic("等差数列", note="首项\r\n末项")]
    export(tmp_path, topics)
    assert not vault.read_notes(tmp_path, topics)
    with ZipFile(BytesIO(vault.zip_vault(tmp_path))) as archive:
        assert "首项\n末项" in archive.read("知识点/等差数列.md").decode()
    native.append_note(tmp_path, "等差数列", "校验")
    assert vault.read_notes(tmp_path, topics) == {"等差数列": "首项\n末项\n校验"}


def test_custom_properties_survive_grading_but_do_not_enter_the_archive(tmp_path):
    topics = [topic("切线方程")]
    export(tmp_path, topics)
    native.set_property(tmp_path, "切线方程", "个人复习安排", ["周三", "周六"])
    native.append_note(tmp_path, "切线方程", "先求切点坐标")
    assert vault.read_notes(tmp_path, topics) == {"切线方程": "先求切点坐标"}
    topics[0].update(mastery=78, attempts=2, note="先求切点坐标")
    assert not export(tmp_path, topics)["conflicts"]
    properties = native.read_note(tmp_path, "切线方程")["frontmatter"]
    assert properties["个人复习安排"] == ["周三", "周六"]
    assert properties["掌握度"] == 78
    assert not vault.read_notes(tmp_path, topics)
    with ZipFile(BytesIO(vault.zip_vault(tmp_path))) as archive:
        page = archive.read("知识点/切线方程.md").decode()
        assert "个人复习安排" not in page and "先求切点坐标" in page
    native.set_property(tmp_path, "切线方程", "掌握度", 100)
    assert export(tmp_path, topics)["conflicts"] == ["知识点/切线方程.md"]


def test_zip_includes_only_the_active_plan_without_app_state(tmp_path):
    topics = [topic("数列通项"), topic("前n项和", note="不在当前计划")]
    export(tmp_path, topics)
    (tmp_path / ".obsidian").mkdir()
    (tmp_path / ".obsidian/config.json").write_text("{}", encoding="utf8")
    (tmp_path / "私人.md").write_text("不应导出", encoding="utf8")
    (tmp_path / "知识点/自己新建.md").write_text("不能混入", encoding="utf8")
    export(tmp_path, topics[:1])
    with ZipFile(BytesIO(vault.zip_vault(tmp_path))) as archive:
        assert set(archive.namelist()) == {
            vault.ENTRY,
            vault.CANVAS,
            "章节/选择性必修第二册 · 数列.md",
            "知识点/数列通项.md",
        }
        assert "我的补充" in archive.read("知识点/数列通项.md").decode()
    assert (tmp_path / "知识点/前n项和.md").is_file()
    native.append_note(tmp_path, "数列通项", "还未同步")
    with pytest.raises(ValueError, match="同步"):
        vault.zip_vault(tmp_path)


@pytest.mark.parametrize(
    "name", ["../私密", "A/B", r"a\b", "A:流", "A|B", "CON", ".git", "a]]", "b\nc"]
)
def test_unportable_paths_are_rejected_before_writing(tmp_path, name):
    with pytest.raises(ValueError):
        export(tmp_path, [topic(name)])
    assert not list(tmp_path.iterdir())


def test_foreign_root_invalid_url_and_unsafe_filenames(tmp_path):
    topics = [topic("数列通项")]
    (tmp_path / "其他.md").write_text("我的旧笔记", encoding="utf-8")
    with pytest.raises(ValueError, match="独立目录"):
        export(tmp_path, topics)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["其他.md"]
    with pytest.raises(ValueError, match="地址"):
        vault.export_vault(tmp_path / "ok", PROFILE, topics, "javascript:void(0)")
    with pytest.raises(ValueError, match="重复"):
        export(tmp_path / "ok", [topic("n"), topic("N")])


def test_reject_hard_link_without_reading_or_overwriting_target(tmp_path):
    root = tmp_path / "learner"
    topics = [topic("切线方程")]
    export(root, topics)
    external = tmp_path / "other.md"
    external.write_text("保留", encoding="utf-8")
    path = root / "知识点/切线方程.md"
    path.unlink()
    path.hardlink_to(external)
    for operation in (
        lambda: export(root, topics),
        lambda: vault.read_notes(root, topics),
        lambda: vault.zip_vault(root),
    ):
        with pytest.raises(ValueError, match="链接"):
            operation()
    assert external.read_text("utf8") == "保留"


def test_reject_directory_escape(tmp_path):
    root = tmp_path / "learner"
    external = tmp_path / "external"
    external.mkdir()
    if sys.platform == "win32":
        # Junctions are real Windows reparse points and need no developer mode.
        import _winapi

        _winapi.CreateJunction(str(external), str(root))
    else:
        root.symlink_to(external, target_is_directory=True)
    with pytest.raises(ValueError, match="链接"):
        export(root, [topic("切线方程")])
    assert not any(external.iterdir())


def test_tampered_manifest_never_reads_external_paths(tmp_path):
    export(tmp_path, [topic("切线方程")])
    state = tmp_path / ".deeptutor-vault.json"
    raw = json.loads(state.read_text("utf8"))
    raw["pages"]["知识点/../../外部.md"] = {"file": "00"}
    raw["active"].append("知识点/../../外部.md")
    state.write_text(json.dumps(raw), encoding="utf8")
    with pytest.raises(ValueError, match="路径"):
        vault.zip_vault(tmp_path)


def test_integrity_during_concurrent_exports(tmp_path):
    with ThreadPoolExecutor(3) as pool:
        results = list(
            pool.map(lambda n: export(tmp_path, [topic("切线方程", mastery=n)]), [40, 70, 88])
        )
    assert all(not x["conflicts"] for x in results)
    with ZipFile(BytesIO(vault.zip_vault(tmp_path))) as archive:
        assert archive.testzip() is None
        assert archive.read("知识点/切线方程.md").decode() == (
            tmp_path / "知识点/切线方程.md"
        ).read_text("utf-8")


def test_edit_between_render_and_atomic_rename_is_protected(tmp_path, monkeypatch):
    topics = [topic("切线方程")]
    export(tmp_path, topics)
    original = vault._publish

    def during_publish(path, before, after):
        if path.name == "切线方程.md":
            native.append_note(tmp_path, "切线方程", "并发输入")
        return original(path, before, after)

    monkeypatch.setattr(vault, "_publish", during_publish)
    topics[0]["mastery"] = 70
    assert export(tmp_path, topics)["conflicts"] == ["知识点/切线方程.md"]
    assert vault.read_notes(tmp_path, topics) == {"切线方程": "并发输入"}


def test_all_curriculum_cards_have_distinct_local_targets(tmp_path):
    topics = [
        topic(name, chapter=title, book=book)
        for book, _, title, concepts in CURRICULUM
        for name in concepts.split()
    ]
    result = export(tmp_path, topics)
    assert not result["conflicts"] and not result["skipped"]
    with ZipFile(BytesIO(vault.zip_vault(tmp_path))) as archive:
        assert len(archive.infolist()) == len(topics) + len(CURRICULUM) + 2
