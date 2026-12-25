"""Local-only integration checks for curated paper snapshots and the textbook shelf."""

from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3
from types import SimpleNamespace

import pytest

from deeptutor.services.practice import exam_bank
from deeptutor.services.practice import tutor_bank as bank
from deeptutor.services.practice.exam_schema import SCHEMA
from deeptutor.services.practice.exam_sources import EXAM_SNAPSHOTS
from deeptutor.services.practice.tutor_plan import public_questions
from deeptutor.services.workspace.context import WorkspaceScope, workspace_context


def create_bank(path: Path, image: bytes, *, name: str = "自编试卷") -> None:
    with closing(sqlite3.connect(path)) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO papers VALUES(1,2026,?,'paper.pdf','demo')", (name,))
        db.execute("INSERT INTO chapters VALUES(1,'拓展',1,'我的专题')")
        db.executemany(
            "INSERT INTO knowledge_points VALUES(?,1,?)",
            [(1, "数列通项"), (2, "等差数列"), (3, "我的新考点")],
        )
        db.execute("INSERT INTO questions VALUES(7,1,5,'单选题','数列题','题干与选项')")
        db.execute("INSERT INTO question_images VALUES(7,?)", (image,))
        db.executemany("INSERT INTO question_knowledge VALUES(7,?,?)", [(1, 0), (2, 1)])
        db.commit()


@pytest.fixture
def path(tmp_path, monkeypatch):
    db = tmp_path / "题库 #1.sqlite3"
    monkeypatch.setattr(exam_bank, "bank_path", lambda: db)
    return db


def test_drills_only_without_creating_missing_database(path):
    questions = bank.questions()
    assert questions and all(q["id"] < 0 and q["source"] == "drill" for q in questions)
    assert all(q["year"] is None and q["number"] == -q["id"] for q in questions)
    assert len(questions) == len({q["id"] for q in questions}) == 163
    assert {q["tags"][0] for q in questions} == {t["name"] for t in bank.curriculum(3)}
    assert all(q["answer"] and q["explanation"] for q in questions)
    assert bank.question_image(-1) is bank.question_image(7) is None
    assert not path.exists()
    assert [len(bank.curriculum(n)) for n in (1, 2, 3)] == [74, 54, 141]
    assert not path.exists()
    with pytest.raises(ValueError):
        bank.curriculum(0)


def test_primary_first_read_only_cache_and_image_match(path, monkeypatch):
    original = b"reviewed test crop"
    create_bank(path, original)
    before = path.read_bytes()
    monkeypatch.setitem(bank._REVIEWED, sha256(original).hexdigest(), ("B", "先计算公差"))
    first = bank.questions()[-1]
    assert first == {
        "id": 7,
        "kind": "单选题",
        "title": "数列题",
        "text": "题干与选项",
        "tags": ["等差数列", "数列通项"],
        "answer": "B",
        "explanation": "先计算公差",
        "options": [],
        "source": "curated",
        "paper": "自编试卷",
        "number": 5,
        "year": 2026,
    }
    assert bank.question_image(7) == original
    assert bank.question_image(99) is None
    hits = bank._paper_rows.cache_info().hits
    first["tags"].clear()
    first.pop("answer")
    second = bank.questions()[-1]
    assert bank._paper_rows.cache_info().hits == hits + 1
    assert second["tags"] == ["等差数列", "数列通项"] and second["answer"] == "B"
    assert path.read_bytes() == before

    # Same title, ID, paper number and year. A changed crop no longer has a known key.
    with closing(sqlite3.connect(path)) as db:
        db.execute("UPDATE question_images SET png=? WHERE question_id=7", (b"replacement",))
        db.commit()
    updated = bank.questions()[-1]
    assert updated["source"] == "paper" and not updated["answer"] and not updated["explanation"]
    assert bank.question_image(7) == b"replacement"


def test_named_uploads_are_distinct_from_gaokao_without_exposing_file_identifiers(
    path, monkeypatch
):
    create_bank(path, b"some question", name="全国一卷")
    paper = exam_bank.catalog(path)["papers"][0]
    assert paper == {"id": 1, "year": 2026, "name": "全国一卷", "total": 1, "gaokao": False}
    upload = public_questions([bank.questions()[-1]], "等差数列", {})[0]
    assert not upload["gaokao"]
    monkeypatch.setitem(EXAM_SNAPSHOTS, "demo", "checked-copy")
    bank._paper_rows.cache_clear()
    assert exam_bank.catalog(path)["papers"][0]["gaokao"]
    original = public_questions([bank.questions()[-1]], "等差数列", {})[0]
    assert original["gaokao"] and original["id"] == upload["id"]
    assert original["source"] == "paper" and not original["verified"]
    assert not {"sha256", "answer", "pdf_path", "explanation"}.intersection(original)


def test_new_paper_in_open_wal_and_custom_curriculum_are_visible(path):
    create_bank(path, b"demo")
    assert bank.curriculum(3)[-1]["name"] == "我的新考点"
    assert not any(t["name"] == "我的新考点" for t in bank.curriculum(2))
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA wal_autocheckpoint=0")
        assert [q["id"] for q in bank.questions() if q["id"] > 0] == [7]
        db.execute("INSERT INTO papers VALUES(2,2027,'新试卷','new.pdf','next')")
        db.execute("INSERT INTO questions VALUES(8,2,1,'填空题','练习','完整题干')")
        db.execute("INSERT INTO question_knowledge VALUES(8,3,1)")
        db.execute("INSERT INTO question_images VALUES(8,?)", (b"new image",))
        db.commit()
        rows = [q for q in bank.questions() if q["id"] > 0]
        assert [q["id"] for q in rows] == [8, 7]
        assert rows[0]["tags"] == ["我的新考点"]
        assert bank.question_image(8) == b"new image"


def test_same_ids_in_another_workspace_do_not_reuse_private_answers(tmp_path, monkeypatch):
    folders = {"": tmp_path / "admin", "study": tmp_path / "student"}
    for name, root in folders.items():
        root.mkdir()
        create_bank(root / "bank.sqlite3", name.encode() or b"owner", name=name or "个人试卷")
    monkeypatch.setattr(
        exam_bank, "bank_path", lambda: folders[bank.current_workspace_id()] / "bank.sqlite3"
    )
    monkeypatch.setitem(bank._REVIEWED, sha256(b"owner").hexdigest(), ("A", "专属解析"))
    assert bank.questions()[-1]["source"] == "curated"
    with workspace_context(WorkspaceScope("study", tmp_path, folders["study"])):
        assert bank.question_image(7) == b"study"
        private = bank.questions()[-1]
        assert private["paper"] == "study"
        assert private["source"] == "paper" and not private["answer"]
    assert bank.question_image(7) == b"owner"
    assert bank.questions()[-1]["answer"] == "A"


def test_textbook_links_are_fixed_and_local_to_default_admin(tmp_path, monkeypatch, path):
    home = tmp_path / "app"
    monkeypatch.setattr(bank, "get_runtime_home", lambda: home)
    user = SimpleNamespace(is_admin=True)
    monkeypatch.setattr(bank, "get_current_user", lambda: user)
    assert bank.textbook("等差数列") is None
    root = tmp_path / "教材资源" / "高中数学·人教A版"
    root.mkdir(parents=True)
    books = {}
    for number in "一二三":
        pdf = root / f"普通高中教科书·数学（A版）选择性必修 第{number}册.pdf"
        pdf.touch()
        books[number] = pdf
    assert bank.textbook("等差数列") == (books["二"], 17)
    assert bank.textbook("椭圆标准方程") == (books["一"], 110)
    assert bank.textbook("离心率") == (books["一"], 117)
    assert bank.textbook("列联表") == (books["三"], 129)
    assert all(bank.textbook(t["name"]) for t in bank.curriculum(2))
    assert bank.textbook("../其他文件.pdf") is None
    assert bank.textbook("交集") is None
    mandatory = {}
    for number in "一二":
        pdf = root / f"普通高中教科书·数学（A版）必修 第{number}册.pdf"
        pdf.touch()
        mandatory[number] = pdf
    assert bank.textbook("交集") == (mandatory["一"], 18)
    assert bank.textbook("向量夹角") == (mandatory["二"], 41)
    assert all(bank.textbook(t["name"]) for t in bank.curriculum(1))
    assert bank.textbook("等差数列") == (books["二"], 17)
    with workspace_context(WorkspaceScope("study", tmp_path, tmp_path / "student")):
        assert bank.textbook("等差数列") is None
    user.is_admin = False
    assert bank.textbook("等差数列") is None
