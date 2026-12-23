"""Independent Obsidian edits in the same student sync, with a temporary SQLite store."""

from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from deeptutor.api.routers.math_tutor import router
from deeptutor.capabilities.obsidian import vault as native
from deeptutor.services.path_service import PathService
from deeptutor.services.practice import tutor_bank as bank
from deeptutor.services.practice import tutor_registration as registration
from deeptutor.services.practice import tutor_store as store
from deeptutor.services.practice import tutor_vault as vault


@pytest.fixture
def student(tmp_path, monkeypatch):
    paths = PathService(workspace_root=tmp_path)
    monkeypatch.setattr(registration, "get_path_service", lambda: paths)
    monkeypatch.setattr(registration, "register_study_vault", lambda _: "数学学习库")
    monkeypatch.setattr(bank.exam_bank, "bank_path", lambda: tmp_path / "empty.sqlite3")
    monkeypatch.setattr(bank, "textbook", lambda _: None)
    monkeypatch.setattr(store, "current_workspace_id", lambda: "class")
    monkeypatch.setattr(store, "get_current_user", lambda: SimpleNamespace(is_admin=True))
    monkeypatch.setattr(store, "_model", lambda: {"configured": False})
    monkeypatch.setenv("DEEPTUTOR_TUTOR_PUBLIC_URL", "http://localhost:3785/learning/tutor")
    app = FastAPI()
    app.include_router(router, prefix="/course")
    with TestClient(app) as client:
        assert client.post("/course/profile", json={"goal": "高二等差数列"}).is_success
        yield client, registration.vault_root()


@pytest.mark.parametrize(("blocked", "clean"), [("等差数列", "等比数列"), ("等比数列", "等差数列")])
def test_import_uncontested_page_then_resolve_other_page_and_download(student, blocked, clean):
    client, root = student
    blocked_rel = f"知识点/{blocked}.md"
    clean_rel = f"知识点/{clean}.md"
    native.append_note(root, blocked, "纸上解法")
    native.append_note(root, clean, "    先写递推式  \n\n[[我的推导]]  \n")
    native.set_property(root, clean, "复习安排", "周五")
    original = (root / blocked_rel).read_bytes()
    clean_text = (root / clean_rel).read_text(encoding="utf-8")
    store.save_note(blocked, "网页解法", "")
    assert store.state(clean)["vault"]["skipped"] == [clean_rel]
    result = client.post("/course/vault?read=true")
    assert result.status_code == 200 and result.json() == {"imported": 1}
    course = client.get("/course", params={"topic": clean}).json()
    assert course["current"]["note"] == "先写递推式  \n\n[[我的推导]]"
    assert course["vault"]["conflicts"] == [blocked_rel]
    assert course["vault"]["skipped"] == []
    assert course["vault"]["knowledge_base"] == "数学学习库"
    assert store.state(blocked)["current"]["note"] == "网页解法"
    assert (root / blocked_rel).read_bytes() == original
    assert (root / clean_rel).read_text(encoding="utf-8") == clean_text
    assert client.get("/course/vault.zip").status_code == 422

    # Re-reading does not duplicate the imported addition or mask the one
    # remaining conflict. The student can still align both versions by hand.
    retry = client.post("/course/vault?read=true")
    assert retry.status_code == 422 and "两端" in retry.json()["detail"]
    assert (root / blocked_rel).read_bytes() == original
    assert store.state(clean)["current"]["note"].count("我的推导") == 1
    native.append_note(root, blocked, "网页解法")
    store.save_note(blocked, "纸上解法\n网页解法", "网页解法")
    assert client.post("/course/vault?read=true").json() == {"imported": 0}
    assert not store.state(blocked)["vault"]["conflicts"]
    with ZipFile(BytesIO(client.get("/course/vault.zip").content)) as archive:
        assert "纸上解法\n网页解法" in archive.read(blocked_rel).decode()
        assert "先写递推式" in archive.read(clean_rel).decode()
        assert "复习安排" not in archive.read(clean_rel).decode()


def test_invalid_edited_pages_are_reported_individually_and_default_read_stays_strict(student):
    client, root = student
    first = root / "知识点/等差数列.md"
    second = root / "知识点/等比数列.md"
    original = first.read_text(encoding="utf-8")
    first.write_text(original.replace(vault.NOTES, "\n## 我改了标题\n"), encoding="utf-8")
    native.append_note(root, "等比数列", "记" * 4001)
    native.append_note(root, "前n项和", "先分组求和")
    untouched = [path.read_bytes() for path in (first, second)]
    topics = [{"name": name} for name in ("等差数列", "等比数列", "前n项和")]
    with pytest.raises(ValueError, match="我的补充"):
        vault.read_notes(root, topics)
    conflicts = {}
    assert vault.read_notes(root, topics, conflicts=conflicts) == {"前n项和": "先分组求和"}
    assert "我的补充" in conflicts["知识点/等差数列.md"]
    assert "4000" in conflicts["知识点/等比数列.md"]
    assert client.post("/course/vault?read=true").json() == {"imported": 1}
    state = store.state("前n项和")
    assert state["current"]["note"] == "先分组求和"
    assert set(state["vault"]["conflicts"]) == set(conflicts)
    assert [path.read_bytes() for path in (first, second)] == untouched
    with pytest.raises(ValueError, match="未同步"):
        vault.zip_vault(root)


def test_unreadable_file_aborts_import_without_partial_changes(student):
    client, root = student
    native.append_note(root, "等差数列", "未同步")
    (root / "知识点/等比数列.md").write_bytes(b"\xff")
    response = client.post("/course/vault?read=true")
    assert response.status_code == 422 and "UTF-8" in response.json()["detail"]
    assert store.state("等差数列")["current"]["note"] == ""
    assert "未同步" in native.read_note(root, "等差数列")["body"]
