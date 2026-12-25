"""A real workspace, SQLite history, vault, and the FastAPI boundary. No network."""

import asyncio
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4
from zipfile import ZipFile

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
import pytest

from deeptutor.api.routers.math_tutor import router
from deeptutor.services.path_service import PathService
from deeptutor.services.practice import tutor_bank as bank
from deeptutor.services.practice import (
    tutor_coach,
    tutor_image,
    tutor_runtime,
)
from deeptutor.services.practice import tutor_plan as plan
from deeptutor.services.practice import tutor_registration as registration
from deeptutor.services.practice import tutor_store as store


def uid():
    return str(uuid4())


@pytest.fixture
def student(tmp_path, monkeypatch):
    paths = PathService(workspace_root=tmp_path)
    monkeypatch.setattr(registration, "get_path_service", lambda: paths)
    monkeypatch.setattr(registration, "register_study_vault", lambda root: "数学学习库")
    monkeypatch.setattr(bank.exam_bank, "bank_path", lambda: tmp_path / "papers.sqlite3")
    monkeypatch.setattr(bank, "textbook", lambda name: None)
    monkeypatch.setattr(store, "current_workspace_id", lambda: "study-1")
    monkeypatch.setattr(store, "get_current_user", lambda: SimpleNamespace(is_admin=True))
    from deeptutor.services.config import provider_runtime
    from deeptutor.services.config.model_catalog import ModelCatalogService

    catalog = {
        "services": {
            "llm": {
                "profiles": [
                    {
                        "id": "private-profile",
                        "name": "https://example.invalid/v1",
                        "binding": "custom",
                        "api_key": "test-key-one",
                        "base_url": "https://example.invalid/v1",
                        "models": [
                            {
                                "id": "private-id",
                                "model": "study",
                                "capabilities": {"vision": True},
                            },
                            {
                                "id": "private-id2",
                                "model": "text-only",
                                "capabilities": {"vision": False},
                            },
                        ],
                    }
                ]
            }
        }
    }
    service = ModelCatalogService(path=tmp_path / "models.json")
    monkeypatch.setattr(service, "load", lambda: catalog)
    monkeypatch.setattr(provider_runtime, "get_model_catalog_service", lambda: service)
    monkeypatch.setattr("deeptutor.services.config.get_model_catalog_service", lambda: service)
    monkeypatch.setattr(tutor_runtime, "current_workspace_id", lambda: "study-1")
    monkeypatch.setenv("DEEPTUTOR_TUTOR_PUBLIC_URL", "http://localhost:3785/learning/tutor?other=1")
    app = FastAPI()
    app.include_router(router, prefix="/course")
    with TestClient(app) as client:
        yield client


TOPIC = "等差数列"


def create(client):
    response = client.post("/course/profile", json={"goal": "我是高二学生，想补一补等差数列"})
    assert response.status_code == 200
    return response.json()


def choose(client, index=0):
    view = client.get("/course/model").json()
    choice = view["options"][index]["id"]
    response = client.put("/course/model", json={"id": choice})
    assert response.status_code == 200
    return response.json()["model"]["revision"]


def attempt(client, solution="C", **fields):
    return client.post(
        "/course/attempt",
        data={
            "topic": TOPIC,
            "request_id": uid(),
            "question_id": -1,
            "solution": solution,
            **fields,
        },
    )


def chat(client, message, **fields):
    return client.post(
        "/course/chat", json={"topic": TOPIC, "request_id": uid(), "message": message, **fields}
    )


@pytest.mark.parametrize(
    ("goal", "grade"),
    [
        ("高中一年级", 1),
        ("我是高 二", 2),
        ("高２数学", 2),
        ("11年级", 2),
        ("十二年级", 3),
        ("Grade 10", 1),
    ],
)
def test_grade(goal, grade):
    assert plan.parse_grade(goal) == grade


@pytest.mark.parametrize("goal", ["我想提高成绩", "高一还是高二", "初二"])
def test_no_guess(goal):
    with pytest.raises(ValueError):
        plan.parse_grade(goal)


def test_course_and_map(student):
    assert student.get("/course").json()["profile"] is None
    assert student.get("/course").headers["cache-control"] == "private, no-store"
    assert student.post("/course/profile", json={"goal": "数学"}).status_code == 422
    assert student.get("/course/vault.zip").status_code == 422
    snapshot = create(student)
    assert len(snapshot["topics"]) == 54
    assert all(t["mastery"] is None and t["count"] for t in snapshot["topics"])
    assert snapshot["current"]["name"] == TOPIC
    q = snapshot["questions"][0]
    assert q["id"] == -1 and "answer" not in q and "explanation" not in q
    assert len({n["name"] for n in snapshot["topics"]}) == 54
    assert len(snapshot["collection"]) == 86
    assert all(not set(q).intersection({"answer", "explanation"}) for q in snapshot["collection"])
    assert snapshot["vault"]["knowledge_base"] == "数学学习库"
    assert student.get("/course", params={"topic": "不存在"}).status_code == 422
    assert student.get("/course/textbook", params={"topic": "../test"}).status_code == 404
    data = student.get("/course/vault.zip")
    with ZipFile(BytesIO(data.content)) as archive:
        assert "数学学习画布.canvas" in archive.namelist()
        page = archive.read("知识点/等差数列.md").decode()
        assert "dt_workspace=study-1" in page and "practice=1" in page and "other=1" in page
        assert not any(".sqlite" in name for name in archive.namelist())


@pytest.mark.parametrize(
    ("goal", "topics", "count"), [("高一", 74, 100), ("高二", 54, 86), ("高三总复习", 141, 199)]
)
def test_offline_collection_covers_every_grade_without_keys(student, goal, topics, count):
    response = student.post("/course/profile", json={"goal": goal})
    assert response.status_code == 200
    course = response.json()
    assert len(course["topics"]) == topics
    assert all(t["count"] for t in course["topics"])
    assert len(course["collection"]) == count
    assert all(
        q["source"] == "drill" and not {"answer", "explanation"}.intersection(q)
        for q in course["questions"] + course["collection"]
    )


def test_rehearsal_status_is_server_only(student, monkeypatch):
    monkeypatch.delenv("DEEPTUTOR_TUTOR_REHEARSAL", raising=False)
    assert not student.get("/course?rehearsal=1").json()["rehearsal"]
    monkeypatch.setenv("DEEPTUTOR_TUTOR_REHEARSAL", "1")
    assert student.get("/course").json()["rehearsal"]
    assert create(student)["rehearsal"]


def test_public_collection_is_scoped_and_redacted():
    base = bank.drills()[0] | {"source": "drill", "year": None, "number": 1, "paper": "原创练习"}
    mixed = [
        {**base, "id": 11, "source": "curated", "text": "raw paper OCR"},
        {**base, "id": 12, "source": "paper", "personal_key": True},
        {**base, "id": 13, "source": "paper", "answer": ""},
        {**base, "id": 14, "source": "curated", "tags": ["交集"]},
        base,
    ]
    visible = plan.collection(mixed, bank.curriculum(2), {-1: 1})
    assert [q["id"] for q in visible] == [11, -1]
    assert visible[0]["text"] == "" and visible[1]["tried"]
    assert all("answer" not in q and "explanation" not in q for q in visible)


def test_step_evidence_and_idempotency(student):
    create(student)
    key = uid()
    result = attempt(student, request_id=key).json()
    assert result["changes"] == [{"name": TOPIC, "before": None, "after": 33}]
    assert result["recommendation"]["id"] == -2
    assert attempt(student, request_id=key).json() == result
    assert attempt(student, request_id=key, question_id=-2).status_code == 409
    assert attempt(student, question_id=-7).status_code == 422
    assert attempt(student, question_id=-1000).status_code == 422
    assert attempt(student, "推导还没完成").json()["changes"] == []
    assert attempt(student, "B").json()["changes"] == [{"name": TOPIC, "before": 33, "after": 50}]
    state = student.get("/course").json()
    assert len(state["attempts"]) == 3 and state["current"]["attempts"] == 2
    assert state["questions"][0]["id"] == -1 and state["questions"][0]["tried"]
    assert state["collection"][0]["tried"]
    assert state["recent"][0]["solution"] == "B"
    assert next(t for t in state["topics"] if t["name"] == "数列通项")["mastery"] is None
    assert not store.state("数列通项")["attempts"]
    assert state["recommendation"]["id"] != -1
    assert "掌握度 50%" in (registration.vault_root() / "知识点/等差数列.md").read_text("utf-8")


def test_mistakes_group_by_question_and_only_change_on_assessed_answers(student):
    assert create(student)["mistakes"] == []
    attempt(student, "不会做")
    assert store.state()["mistakes"] == []
    attempt(student, "C")
    attempt(student, "继续想想")
    first = store.state()["mistakes"]
    assert len(first) == 1 and first[0]["id"] == -1 and first[0]["topic"] == TOPIC
    assert first[0]["misses"] == 1 and not first[0]["corrected"]
    overview = registration.vault_root() / "00 数学学习地图.md"
    pending = overview.read_text(encoding="utf-8")
    assert "### 待订正" in pending and "question=-1" in pending and "practice=1" in pending
    assert "不符" in first[0]["feedback"]
    assert not set(first[0]) & {"solution", "answer", "steps", "request_id"}
    attempt(student, "B", topic="数列通项")
    attempt(student, "思考中")
    assert store.state()["mistakes"] == [{**first[0], "corrected": True}]
    marked = overview.read_text(encoding="utf-8")
    assert "### 已订正" in marked and "### 待订正" not in marked
    key = uid()
    attempt(student, "A", request_id=key)
    attempt(student, "A", request_id=key)
    assert store.state()["mistakes"] == [{**first[0], "misses": 2}]
    assert store.create("我是高一")["mistakes"] == []
    assert store.create("我是高三")["mistakes"][0]["misses"] == 2


def test_only_selected_model_receives_a_confirmed_chat_or_diagnosis(student, monkeypatch):
    from deeptutor.services.llm import factory

    model = AsyncMock(return_value=json.dumps({"reply": "代入首项试试。", "status": "question"}))
    monkeypatch.setattr(factory, "complete_with_config", model)
    options = student.get("/course/model")
    assert options.headers["cache-control"] == "private, no-store"
    assert not options.json()["model"]["configured"]
    assert options.json()["selected"] == ""
    for secret in (
        "base_url",
        "example.invalid",
        "host",
        "test-key-one",
        "private-profile",
        "private-id",
    ):
        assert secret not in options.text
    assert student.put("/course/model", json={"id": "", "api_key": "override"}).status_code == 422
    assert student.put("/course/model", json={"id": "not-an-option"}).status_code == 409
    first = choose(student)
    assert create(student)["model"]["revision"] == first
    assert not chat(student, "提示").json()["addition"]
    assert chat(student, "如何求第六项？", use_ai=True).status_code == 409
    conflict = attempt(student, "B", use_ai=True)
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "tutor_model_changed"
    assert store.state()["recent"] == []
    model.assert_not_awaited()
    result = chat(student, "能举例说明吗？", use_ai=True, model_revision=first).json()
    assert result["source"] == "model" and "代入" in result["reply"]
    assert model.await_args.args[0].model == "study"
    model.reset_mock()
    second = choose(student, 1)
    for key in (first, "x" * 64):
        stale = chat(student, "提示", use_ai=True, model_revision=key)
        assert stale.status_code == 409
        assert stale.json()["detail"]["code"] == "tutor_model_changed"
        assert attempt(student, "B", use_ai=True, model_revision=key).status_code == 409
    model.assert_not_awaited()
    assert store.state()["current"]["attempts"] == 0
    model.return_value = json.dumps(
        {
            "verdict": "correct",
            "feedback": "读题正确",
            "steps": ["核对第六项"],
            "next_hint": "思考项数",
            "evidence": [{"topic": TOPIC, "score": 1, "source": "text", "quote": "B"}],
        }
    )
    result = attempt(student, "B", use_ai=True, model_revision=second).json()
    assert result["verdict"] == "correct"
    assert model.await_args.args[0].model == "text-only"
    assert student.put("/course/model", json={"id": ""}).is_success
    assert not store.state()["model"]["configured"]
    assert chat(student, "解释一下", use_ai=True, model_revision=second).status_code == 409
    assert len(store.state()["recent"]) == 1


def test_model_only_updates_substantiated_skills(student, monkeypatch):
    create(student)
    assessor = AsyncMock(
        return_value={
            "verdict": "partial",
            "feedback": "计算有误",
            "steps": ["核对间隔"],
            "next_hint": "再试一次",
            "source": "model",
            "evidence": {TOPIC: 1, "数列通项": 0, "离心率": 1},
        }
    )
    monkeypatch.setattr(tutor_coach, "assess_solution", assessor)
    result = attempt(
        student, "a6=5+6d\n答案：C", use_ai=True, model_revision=choose(student)
    ).json()
    assert [r["after"] for r in result["changes"]] == [67, 33]
    assert result["recommendation"]["topic"] == "数列通项"
    assert result["recommendation"]["id"] != -1
    assert assessor.await_args.kwargs["use_ai"]
    assert "evidence" not in result
    secondary = store.state("数列通项")
    assert secondary["current"]["attempts"] == 1
    assert secondary["mistakes"][0]["feedback"] == "计算有误"
    assert secondary["attempts"] == secondary["recent"] == store.state(TOPIC)["attempts"]
    assert len(secondary["recent"]) == 1
    assert secondary["recommendation"]["id"] != -1
    assert not store.state("离心率")["attempts"]
    reply = chat(student, "我刚才哪一步错了？", topic="数列通项").json()
    assert "核对间隔" in reply["reply"]
    assert store.state("数列通项")["current"]["attempts"] == 1


def test_followup_uses_only_latest_topic_review_without_another_grade(student):
    create(student)
    attempt(student, "C")
    reply = chat(student, "我刚才哪一步错了？").json()
    assert "无法确定" in reply["reply"] and "第六项" in reply["reply"]
    assert "没有可回看" in chat(student, "我刚才哪一步错了？", topic="等比数列").json()["reply"]
    assert "推导错因未确认" in chat(student, "记住这道题的错因").json()["addition"]
    assert store.state()["current"]["attempts"] == 1
    attempt(student, "B")
    assert not chat(student, "记住这道题的错因").json()["addition"]


def test_local_discussion_and_obsidian_roundtrip(student):
    create(student)
    assert not chat(student, "公差是什么？").json()["addition"]
    key = uid()
    response = chat(student, "我发现，等差数列相邻两项的差是常数", request_id=key).json()
    assert response["source"] == "local" and response["addition"]
    assert chat(student, "我发现，等差数列相邻两项的差是常数", request_id=key).json() == response
    state = student.get("/course").json()
    assert len(state["history"]) == 4
    path = registration.vault_root() / "知识点/等差数列.md"
    assert path.read_text("utf-8").count("等差数列相邻两项的差是常数") == 1
    path.write_text(path.read_text("utf-8") + "\n手写补充\n", "utf-8")
    assert student.get("/course/vault.zip").status_code == 422
    assert student.post("/course/vault?read=true").json() == {"imported": 1}
    note = student.get("/course").json()["current"]["note"]
    assert note.endswith("手写补充")
    assert (
        student.put(
            "/course/note", json={"topic": TOPIC, "text": "新内容", "previous": ""}
        ).status_code
        == 409
    )
    assert student.put(
        "/course/note", json={"topic": TOPIC, "text": "新内容", "previous": note}
    ).is_success
    assert "新内容" in path.read_text("utf-8")
    assert student.get("/course/vault.zip").is_success


def test_shorthand_reaches_one_vault_page_and_unclear_notes_never_leak(student):
    create(student)
    vault = registration.vault_root() / "知识点"
    note = "椭圆的焦距是 2c"
    result = chat(student, "我发现" + note).json()
    assert result["topic"] == "椭圆的几何性质" and result["addition"]
    assert [p.stem for p in vault.glob("*.md") if note in p.read_text("utf-8")] == [result["topic"]]
    assert result["addition"] in store.state(result["topic"])["current"]["note"]
    before = {p: p.read_bytes() for p in vault.glob("*.md")}
    for message in ("我发现等比数列和椭圆都值得继续研究", "记住分段函数要看分界点"):
        response = chat(student, message).json()
        assert not response["addition"] and "没有写入" in response["reply"]
    assert not store.state(TOPIC)["current"]["note"]
    assert before == {p: p.read_bytes() for p in vault.glob("*.md")}


def test_classify_to_another_topic_and_change_grade_without_data_loss(student):
    create(student)
    response = chat(student, "我发现等比数列的公比也可以是负数").json()
    assert response["topic"] == "等比数列" and response["addition"]
    assert not store.state()["current"]["note"]
    assert response["addition"] in store.state("等比数列")["current"]["note"]
    attempt(student, "B")
    assert len(store.create("高一函数")["topics"]) == 74
    assert store.state()["recent"] == []
    assert len(store.create("高三总复习")["topics"]) == 141
    assert store.state(TOPIC)["current"]["mastery"] == 67
    assert store.create("高二椭圆")["current"]["name"] == "椭圆标准方程"
    assert "公比" in store.state("等比数列")["current"]["note"]


def test_conflicts_preserve_external_edits_and_grade(student):
    create(student)
    path = registration.vault_root() / "知识点/等差数列.md"
    original = path.read_text("utf-8") + "\n来自 Obsidian\n"
    path.write_text(original, "utf-8")
    attempt(student)
    assert store.state()["vault"]["skipped"]
    store.save_note(TOPIC, "来自网页", "")
    assert store.state()["vault"]["conflicts"]
    assert path.read_text("utf-8") == original
    assert student.post("/course/vault?read=true").status_code == 422
    assert store.state()["current"]["mastery"] == 33
    assert store.state()["current"]["note"] == "来自网页"


def test_no_knowledge_module_or_disk_error_does_not_lose_work(student, monkeypatch):
    create(student)
    monkeypatch.setattr(
        store.vault, "export_vault", lambda *a: (_ for _ in ()).throw(OSError("private-path"))
    )
    assert attempt(student).is_success
    state = store.state()
    assert "private-path" not in state["vault"]["error"]
    assert state["current"]["mastery"] == 33
    assert student.get("/course/vault.zip").status_code == 422


def test_multi_window_submits(student):
    create(student)
    key = uid()

    def submit(i):
        return asyncio.run(store.submit(TOPIC, key if i % 2 == 0 else uid(), -1, "B", None, False))

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(submit, range(6)))
    assert results[0] == results[2] == results[4]
    assert store.state()["current"]["attempts"] == 4


def test_workspace_isolation(student, tmp_path, monkeypatch):
    create(student)
    attempt(student, "B")
    other = PathService(workspace_root=tmp_path / "other")
    monkeypatch.setattr(registration, "get_path_service", lambda: other)
    monkeypatch.setattr(store, "get_current_user", lambda: SimpleNamespace(is_admin=False))
    assert store.state()["profile"] is None
    state = create(student)
    assert state["current"]["mastery"] is None and "path" not in state["vault"]


def test_image_consent_validation_and_privacy(student, monkeypatch):
    create(student)
    data = {"question_id": -1, "request_id": uid(), "topic": TOPIC}
    buf = BytesIO()
    im = Image.new("RGB", (1900, 450), "red")
    im.save(buf, "JPEG", exif=b"Exif\x00\x00private-location")
    files = {"image": ("test.jpg", buf.getvalue(), "image/jpeg")}
    assert student.post("/course/attempt", data=data, files=files).status_code == 422
    data["use_ai"] = "true"
    data["model_revision"] = choose(student)
    assert (
        student.post(
            "/course/attempt", data=data, files={"image": ("fake.png", b"fake")}
        ).status_code
        == 422
    )
    assessor = AsyncMock(
        return_value={
            "verdict": "ungraded",
            "steps": [],
            "feedback": "看不清",
            "source": "ungraded",
            "evidence": {},
            "next_hint": "重新上传",
        }
    )
    monkeypatch.setattr(tutor_coach, "assess_solution", assessor)
    result = student.post("/course/attempt", data=data, files=files)
    assert result.is_success
    url = assessor.await_args.kwargs["image"]
    raw = b64decode(url.split(",")[1])
    assert b"private-location" not in raw
    assert Image.open(BytesIO(raw)).width == 1600
    state = store.state()
    assert state["recent"][0]["has_image"] and url not in json.dumps(state)
    assert not list(registration.vault_root().parent.rglob("*.jpg"))
    monkeypatch.setattr(tutor_image, "MAX_IMAGE_BYTES", 10)
    assert student.post("/course/attempt", data=data, files=files).status_code == 413


def _check(client, check, answer="", working="", action="submit", **options):
    return client.post(
        "/course/correction",
        json={
            "id": check["id"],
            "revision": check["revision"],
            "action": action,
            "answer": answer,
            "working": working,
            **options,
        },
    )


def test_check_stages_persist_and_do_not_leak_answer_or_award_duplicate_credit(student):
    create(student)
    key = uid()
    wrong = attempt(student, "a₆＝5＋6×3＝23\n答案：C", request_id=key).json()
    assert wrong["verdict"] == "incorrect" and not wrong["steps"]
    assert wrong["changes"][0]["after"] == 33
    first = wrong["correction"]
    assert first["stage"] == "repair" and "5+6" in first["quote"]
    assert "参考答案为 B" not in json.dumps(store.state(), ensure_ascii=False)
    assert _check(student, first, action="next").status_code == 409
    assert _check(student, first, "1/0").status_code == 422
    assert _check(student, first, "5", score=1).status_code == 422
    hint = _check(student, first, "6").json()["correction"]
    assert hint["stage"] == "repair" and hint["repair_errors"] == 1 and not hint["reteach"]
    assert _check(student, first, "6").json()["correction"] == hint
    assert _check(student, first, "5").status_code == 409
    help_ = _check(student, hint, "7").json()["correction"]
    assert help_["reteach"] and "台阶" in help_["reteach"]
    one = _check(student, help_, "10/2").json()["correction"]
    assert one["stage"] == "transfer" and one["work_label"]
    assert store.state()["checks"][0]["correction"] == one
    assert store.state()["current"]["mastery"] == 33
    assert _check(student, one, "42").status_code == 422
    missed = _check(student, one, "42", "9").json()["correction"]
    assert missed["stage"] == "reteach" and "结果对了" in missed["feedback"]
    assert not missed["history"][-1]["method_ok"] and missed["history"][-1]["answer_ok"]
    assert _check(student, missed, "42", "6").status_code == 409
    assert not missed["prompt"]
    second = _check(student, missed, action="next").json()["correction"]
    assert second["stage"] == "transfer" and second["prompt"] != one["prompt"]
    assert store.state()["current"]["mastery"] == 33
    done = _check(student, second, "22", "7").json()
    assert done["correction"]["stage"] == "passed"
    assert done["correction"]["change"] == {"name": TOPIC, "before": 33, "after": 50}
    assert done["steps"] == []  # the original problem still needs an independent retry
    assert _check(student, second, "22", "7").json() == done
    assert attempt(student, "C", request_id=key).json() == done
    assert _check(student, done["correction"], "22", "7").status_code == 409
    state = store.state()
    assert state["current"]["attempts"] == 2 and state["current"]["mastery"] == 50
    assert state["mistakes"][0]["verification"]["stage"] == "passed"
    assert not state["mistakes"][0]["corrected"]
    vault = registration.vault_root() / "00 数学学习地图.md"
    assert "已通过换题" in vault.read_text(encoding="utf-8")
    retry = attempt(student, "B").json()
    assert "5 次公差" in "".join(retry["steps"])
    assert store.state()["mistakes"][0]["corrected"]
    assert not store.state()["checks"] and store.state()["current"]["mastery"] == 60


def test_old_checks_never_score_again_and_recover_after_grade_switch(student):
    create(student)
    older = attempt(student).json()["correction"]
    check = attempt(student, "A").json()["correction"]
    assert _check(student, older, "5").status_code == 409
    store.create("我是高一")
    assert _check(student, check, "5").status_code == 409
    store.create("我是高二")
    assert store.state()["checks"][0]["correction"] == check
    assert _check(student, check, "5").status_code == 200


def test_worked_methods_check_api_exact_grade_scope_and_no_score(student):
    state = student.post("/course/profile", json={"goal": "高二，想学错位相减"}).json()
    assert state["current"]["name"] == "数列求和"
    method = state["current"]["lesson"]["guides"][0]
    assert method["question_id"] == -501
    assert all(k not in method for k in ("answer", "why", "check"))
    request = {"topic": "数列求和", "title": method["title"], "answer": "1284/2"}
    assert student.post("/course/method-check", json=request).json()["correct"]
    assert not student.post("/course/method-check", json={**request, "answer": "641.99"}).json()[
        "correct"
    ]
    assert (
        student.post("/course/method-check", json={**request, "answer": "640+2"}).status_code == 422
    )
    assert not store.state()["current"]["attempts"] and not store.state()["recent"]
    topic_file = registration.vault_root() / "知识点/数列求和.md"
    text = topic_file.read_text("utf-8")
    assert r"\sum_{k=1}^{n}k\,2^k" in text and "错位相减" in text
    store.create("我是高一")
    assert student.post("/course/method-check", json=request).status_code == 422


def _import_quiz():
    from deeptutor.services.practice.exam_pdf import split_paper
    from deeptutor.services.practice.exam_topics import classify
    from scripts import prepare_math_tutor_demo as demo

    pdf = demo.make_paper()
    tags = [classify(row.text) for row in split_paper(pdf)]
    bank.exam_bank.save_paper(
        bank.exam_bank.bank_path(), pdf, 2026, "随堂小测", tags, ["C", "B", "48", ""]
    )
    return {q["number"]: q for q in bank.questions() if q["source"] == "paper"}


def test_imported_quiz_repair_and_transfer_are_local_and_unscored(student, monkeypatch):
    create(student)
    monkeypatch.setattr(store, "_sync", lambda: None)
    items = _import_quiz()
    assert len(items) == 4
    for n, bad, step, first, second in [
        (1, "a₆＝4＋6×2＝16\n答案：D", "14", ("24", "90"), ("11", "32")),
        (2, "c²=25+9=34\n答案：C", "4", ("12", "12/13"), ("15", "15/17")),
        (3, "a₅=3×2⁵=96\n答案：96", "4", ("3", "54"), ("5", "160")),
    ]:
        item = items[n]
        topic = item["tags"][0]
        raw = attempt(student, bad, question_id=item["id"], topic=topic)
        assert raw.is_success, raw.text
        result = raw.json()
        check = result["correction"]
        assert check["stage"] == "repair" and check["origin"] == "template"
        assert check["quote"] and not result["steps"] and "个人答案" in check["feedback"]
        progress = store.state(topic)["current"]["mastery"]
        one = _check(student, check, step).json()["correction"]
        assert one["work_label"] and one["stage"] == "transfer"
        attempt1 = _check(student, one, first[1], "0").json()["correction"]
        assert attempt1["stage"] == "reteach" and "结果对" in attempt1["feedback"]
        two = _check(student, attempt1, action="next").json()["correction"]
        assert two["prompt"] != one["prompt"]
        done = _check(student, two, second[1], second[0]).json()["correction"]
        assert done["stage"] == "passed" and done["change"] is None
        assert store.state(topic)["current"]["mastery"] == progress
        retry = attempt(student, item["answer"], topic=topic, question_id=item["id"]).json()
        assert retry["verdict"] == "correct" and "correction" not in retry


def test_concurrent_transfer_has_only_one_effect(student):
    create(student)
    check = attempt(student).json()["correction"]
    one = _check(student, check, "5").json()["correction"]

    def submit(_):
        return store.check_correction(one["id"], one["revision"], "submit", "42", "6")

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(submit, range(3)))
    assert results[0] == results[1] == results[2]
    assert results[0]["correction"]["stage"] == "passed"
    assert store.state()["current"]["attempts"] == 2


def test_photo_evidence_drives_two_field_repair_without_resending_private_work(
    student, monkeypatch
):
    from scripts import prepare_math_tutor_demo as demo

    create(student)
    question = _import_quiz()[1]
    quote = "a6 = 4 + 6 x 2 = 16"
    response = {
        "verdict": "incorrect",
        "final_answer": "D",
        "feedback": "从首项开始误计了一次增加。",
        "steps": ["参考步骤暂不展示。"],
        "next_hint": "请核对间隔数。",
        "evidence": [{"topic": TOPIC, "source": "image", "quote": quote, "score": 0.0}],
        "repair": {
            "topic": TOPIC,
            "quote": quote,
            "method": "先数间隔再求末项",
            "step": {
                "prompt": "从第1项到第6项共跨几个间隔？",
                "answer": "5",
                "why": "间隔数为6减1。",
            },
            "hint": "先画出第一项和第二项。",
            "reteach": "例如三个点只有两个空隙。",
            "variants": [
                {
                    "prompt": "第一排10个座位，以后每排多3个。第8排有几个座位？",
                    "work_label": "增加次数",
                    "work_answer": "7",
                    "answer": "31",
                    "why": "相隔7排，10加21等于31。",
                },
                {
                    "prompt": "一段等差数列从第4项的12开始，每项增加2，第9项是多少？",
                    "work_label": "相隔几项",
                    "work_answer": "5",
                    "answer": "22",
                    "why": "相隔5项，12加10等于22。",
                },
            ],
        },
    }
    model = AsyncMock(return_value=json.dumps(response, ensure_ascii=False))
    monkeypatch.setattr(tutor_runtime, "complete", model)
    result = student.post(
        "/course/attempt",
        data={
            "question_id": question["id"],
            "topic": TOPIC,
            "request_id": uid(),
            "use_ai": "true",
            "model_revision": choose(student),
        },
        files={"image": ("work.jpg", demo.make_solution(mistaken=True), "image/jpeg")},
    )
    assert result.is_success, result.text
    data = result.json()
    assert data["source"] == "model" and not data["steps"]
    first = data["correction"]
    assert (
        first["origin"] == "model" and first["quote_source"] == "image" and first["quote"] == quote
    )
    assert "增加次数" not in str(data) and "work_answer" not in str(data)
    packet = json.loads(model.await_args.kwargs["prompt"])
    assert packet["图片顺序"] == ["试题原图", "学生解答图"]
    assert "answer" not in packet["question"] and not packet["question"]["text"]
    assert question["title"] not in model.await_args.kwargs["prompt"]
    new = _check(student, first, "5").json()["correction"]
    assert new["work_label"] == "增加次数"
    assert _check(student, new, "31").status_code == 422
    show = _check(student, new, "31", "8").json()["correction"]
    assert show["stage"] == "reteach" and show["history"][-1]["method_ok"] is False
    again = _check(student, show, action="next").json()["correction"]
    done = _check(student, again, "22", "5").json()["correction"]
    assert done["stage"] == "passed" and not done["change"]
    assert model.await_count == 1
    state = store.state()
    assert state["current"]["attempts"] == 1
    assert "data:image/" not in json.dumps(state)
    assert not list(registration.vault_root().parent.rglob("*.jpg"))
