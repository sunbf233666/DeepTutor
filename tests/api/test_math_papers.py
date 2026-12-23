"""Exercise PDF preview, reviewed labels, and atomic imports via the practice API."""

from concurrent.futures import ThreadPoolExecutor
import json
import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pymupdf
import pytest

from deeptutor.api.routers import practice
from deeptutor.services.practice import exam_bank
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
