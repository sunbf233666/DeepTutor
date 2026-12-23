"""Exercise PDF preview, reviewed labels, and atomic imports via the practice API."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pymupdf
import pytest

from deeptutor.api.routers import practice
from deeptutor.services.practice import exam_bank, tutor_bank, tutor_coach
from deeptutor.services.practice.exam_topics import classify


@pytest.fixture
def math_bank(tmp_path, monkeypatch):
    path = tmp_path / "math.sqlite3"
    monkeypatch.setattr(exam_bank, "bank_path", lambda: path)
    app = FastAPI()
    app.include_router(practice.router)
    with TestClient(app) as client:
        yield client, path


def paper(last=2):
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((45, 100), "1. Find the value of sin(2A) and cos(2A).")
        page = doc.new_page()
        page.insert_text((45, 60), "(1) Include the proof.")
        page.insert_text((45, 150), f"{last}. Find the derivative of ln(x).")
        return doc.tobytes()


@pytest.fixture
def mixed_paper():
    with pymupdf.open() as doc:
        page = doc.new_page()
        for i, (section, question) in enumerate(
            [
                ("一、单项选择题", "1. Which is 2 + 2? A. 3 B. 4 C. 5 D. 6"),
                ("二、多项选择题", "2. Select all even numbers. A. 2 B. 3 C. 4 D. 6"),
                ("三、填空题", "3. Calculate (-12) / 20."),
                ("四、解答题", "4. Prove the identity for sin(2A)."),
            ]
        ):
            page.insert_text((45, 50 + i * 130), section, fontname="china-s")
            page.insert_text((45, 100 + i * 130), question)
        return doc.tobytes()


def has_keys(path):
    with closing(sqlite3.connect(path)) as db:
        return bool(
            db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='personal_answer_keys'"
            ).fetchone()
        )


def test_review_images_duplicates_and_rollback(math_bank):
    client, path = math_bank
    files = {"file": ("sample.pdf", paper(), "application/pdf")}
    preview = client.post("/math-papers/preview", files=files).json()
    first, second = preview["questions"]
    assert "二倍角公式" in first["tags"]
    assert first["image"] and "对数函数" in second["tags"]
    assert client.get("/math-papers").json()["papers"] == []
    data = {"year": 2026, "name": "测试卷", "tags": json.dumps([first["tags"], ["unknown"]])}
    assert client.post("/math-papers", data=data, files=files).status_code == 422
    assert client.get("/math-papers").json()["papers"] == []
    assert not list(path.parent.rglob("*.pdf"))
    data["tags"] = json.dumps([first["tags"], ["导数运算", "对数函数"]])

    def save(_):
        response = client.post("/math-papers", data=data, files=files)
        assert response.status_code == 200
        return response.json()

    with ThreadPoolExecutor(2) as executor:
        results = list(executor.map(save, range(2)))
    assert sorted(r["created"] for r in results) == [0, 2]
    paper_id = results[0]["id"]
    assert client.post("/math-papers/preview", files=files).json()["existing"] == paper_id
    rows = client.get(f"/math-papers/{paper_id}/questions").json()
    assert rows[1]["tags"] == ["导数运算", "对数函数"]
    assert client.get(f"/math-papers/images/{rows[0]['id']}").content.startswith(b"\x89PNG")
    assert len(list(path.parent.rglob("*.pdf"))) == 1
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT count(*) FROM source_regions").fetchone()[0] == 3
        assert conn.execute("SELECT count(*) FROM 题目索引").fetchone()[0] == 2
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()


def test_unreadable_or_missing_questions_do_not_import(math_bank):
    client, _ = math_bank
    for raw in (b"invalid", paper(3)):
        response = client.post("/math-papers/preview", files={"file": ("paper.pdf", raw)})
        assert response.status_code == 422
    assert client.get("/math-papers").json()["papers"] == []


@pytest.mark.asyncio
async def test_paper_keys_are_private_and_grade_locally(math_bank, mixed_paper):
    client, path = math_bank
    files = {"file": ("mixed.pdf", mixed_paper, "application/pdf")}
    preview = client.post("/math-papers/preview", files=files).json()["questions"]
    assert [q["kind"] for q in preview] == ["单选题", "多选题", "填空题", "解答题"]
    assert not has_keys(path)
    data = {
        "year": 2026,
        "name": "混合卷",
        "tags": json.dumps([["等差数列"]] * 4),
        "keys": json.dumps(["ｂ", "DCA", "−3 / 5", ""]),
    }
    saved = client.post("/math-papers", data=data, files=files).json()
    assert saved["created"] == 4
    rows = client.get(f"/math-papers/{saved['id']}/questions").json()
    assert all(not {"keys", "answer", "personal_key"} & q.keys() for q in preview + rows)
    assert "-3/5" not in json.dumps(rows)
    with closing(sqlite3.connect(path)) as db:
        texts = [r[0] for r in db.execute("SELECT search_text FROM questions ORDER BY number")]
        assert texts == [q.text for q in exam_bank.split_paper(mixed_paper)]
        assert db.execute("SELECT count(*) FROM personal_answer_keys").fetchone()[0] == 3
        assert not db.execute("PRAGMA foreign_key_check").fetchall()

    data["keys"] = json.dumps(["D", "AB", "9", ""])
    assert client.post("/math-papers", data=data, files=files).json() == {
        "id": saved["id"],
        "created": 0,
    }
    items = [q for q in tutor_bank.questions() if q["id"] > 0]
    assert [q["answer"] for q in items] == ["B", "ACD", "-3/5", ""]
    assert all(q["source"] == "paper" for q in items)
    assert [q.get("personal_key") for q in items] == [True, True, True, None]
    for item, right, wrong in zip(items[:3], ["B", "DCA", "-0.6"], ["D", "AB", "9"], strict=True):
        correct = await tutor_coach.assess_solution(question=item, solution=right)
        incorrect = await tutor_coach.assess_solution(question=item, solution=wrong)
        assert correct["verdict"] == "correct" and incorrect["verdict"] == "incorrect"
    partial = await tutor_coach.assess_solution(question=items[1], solution="AC")
    assert partial["verdict"] == "partial"
    assert partial["evidence"] == {"等差数列": pytest.approx(2 / 3)}
    assert (await tutor_coach.assess_solution(question=items[3], solution="B"))[
        "verdict"
    ] == "ungraded"


def test_invalid_keys_and_incomplete_import_leave_legacy_bank_unchanged(math_bank, mixed_paper):
    client, path = math_bank
    files = {"file": ("mixed.pdf", mixed_paper)}
    data = {"year": 2026, "name": "混合卷", "tags": json.dumps([["等差数列"]] * 4)}
    client.get("/math-papers")
    for bad in (
        "[",
        "null",
        "{}",
        "[]",
        '["B"]',
        '[null, "", "", ""]',
        '["AC", "", "", ""]',
        '["E", "", "", ""]',
        '["", "A", "", ""]',
        '["", "ACA", "", ""]',
        '["", "AE", "", ""]',
        '["", "", "1/0", ""]',
        '["", "", "2 or 3", ""]',
        '["", "", "1+2", ""]',
        '["", "", "", "1"]',
    ):
        response = client.post("/math-papers", data={**data, "keys": bad}, files=files)
        assert response.status_code == 422, bad
    data["keys"] = json.dumps(["B", "ACD", "-3/5", ""])
    invalid = {**data, "tags": json.dumps([["等差数列"]] * 3 + [["unknown"]])}
    assert client.post("/math-papers", data=invalid, files=files).status_code == 422
    assert not has_keys(path)
    assert not list(path.parent.rglob("*.pdf"))
    assert client.get("/math-papers").json()["papers"] == []

    blank = {**data, "keys": json.dumps([""] * 4)}
    assert client.post("/math-papers", data=blank, files=files).json()["created"] == 4
    assert client.post("/math-papers", data=data, files=files).json()["created"] == 0
    assert all(not q["answer"] for q in tutor_bank.questions() if q["id"] > 0)
    assert not has_keys(path)


def test_reviewed_crop_overrides_personal_key(math_bank, mixed_paper, monkeypatch):
    _, path = math_bank
    original = exam_bank.split_paper(mixed_paper)[0]
    monkeypatch.setitem(tutor_bank._REVIEWED, sha256(original.png).hexdigest(), ("B", "已核对解析"))
    exam_bank.save_paper(
        path, mixed_paper, 2026, "混合卷", [["等差数列"]] * 4, keys=["C", "ACD", "0", ""]
    )
    first, second, third, _ = [q for q in tutor_bank.questions() if q["id"] > 0]
    assert first["source"] == "curated" and first["answer"] == "B"
    assert first["explanation"] == "已核对解析" and "personal_key" not in first
    assert second["personal_key"] and third["answer"] == "0"


def test_first_keyed_import_preserves_existing_paper_and_cached_rows(math_bank, mixed_paper):
    _, path = math_bank
    legacy = exam_bank.save_paper(path, paper(), 2025, "旧卷", [["二倍角公式"], ["导数运算"]])
    before = [q for q in tutor_bank.questions() if q["id"] > 0]
    assert len(before) == 2 and not has_keys(path)
    original = exam_bank.paper_questions(path, legacy["id"])
    exam_bank.save_paper(
        path, mixed_paper, 2026, "新卷", [["等差数列"]] * 4, keys=["", "", "25%", ""]
    )
    assert exam_bank.paper_questions(path, legacy["id"]) == original
    updated = [q for q in tutor_bank.questions() if q["id"] > 0]
    assert updated[4:] == before
    assert [q["answer"] for q in updated if q.get("personal_key")] == ["25%"]
    # A manually corrupted key in a local SQLite copy must never reach the grader.
    with closing(sqlite3.connect(path)) as db:
        db.execute("UPDATE personal_answer_keys SET answer='1/0'")
        db.commit()
    assert not any(q.get("personal_key") for q in tutor_bank.questions())


def test_derivative_monotonicity_includes_both_prerequisites():
    labels = classify("已知函数 f(x) = x^3 - 3x，请用导数研究它的单调性。")
    assert labels[0] == "导数与单调性"
    assert {"导数运算", "函数单调性"} <= set(labels)
    assert "导数与单调性" not in classify("判断函数在定义域上的单调性。")


def test_topics_preserve_multiple_concepts():
    assert {"离心率", "椭圆标准方程", "直线与圆锥曲线"} <= set(
        classify("求椭圆的离心率，直线与椭圆相交。")
    )
    assert "指数函数" not in classify("直线 y=3x 与圆相切")
    assert classify("没有足够信息") == []
