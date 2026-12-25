"""No tutor call can silently inherit a launcher's model or a different connection."""

import asyncio
import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from deeptutor.multi_user import model_access
from deeptutor.services import config, llm
from deeptutor.services.config import provider_runtime
from deeptutor.services.config.model_catalog import ModelCatalogService
from deeptutor.services.llm import config as llm_config
from deeptutor.services.llm import factory
from deeptutor.services.model_selection import list_llm_options
from deeptutor.services.path_service import PathService
from deeptutor.services.practice import tutor_record as record
from deeptutor.services.practice import tutor_registration
from deeptutor.services.practice import tutor_runtime as runtime


def profile(index):
    return {
        "id": f"profile-{index}",
        "name": f"https://host-{index}.example/v1",
        "binding": "custom",
        "api_key": f"sk-demo-not-a-key-{index}",
        "base_url": f"https://host-{index}.example/v1",
        "models": [
            {
                "id": f"internal-{index}",
                "model": "math-model",
                "name": "课堂助手",
                "capabilities": {"vision": index == 1},
            }
        ],
    }


@pytest.fixture
def learner(tmp_path, monkeypatch):
    paths = PathService(workspace_root=tmp_path)
    monkeypatch.setattr(tutor_registration, "get_path_service", lambda: paths)
    learner = SimpleNamespace(
        id="one", is_admin=True, workspace="course", profiles=[profile(1), profile(2)]
    )
    catalog = {"services": {"llm": {"profiles": learner.profiles}}}
    learner.catalog = catalog
    service = ModelCatalogService(path=tmp_path / "models.json")
    monkeypatch.setattr(service, "load", lambda: catalog)
    monkeypatch.setattr(config, "get_model_catalog_service", lambda: service)
    monkeypatch.setattr(provider_runtime, "get_model_catalog_service", lambda: service)
    monkeypatch.setattr(runtime, "get_current_user", lambda: learner)
    monkeypatch.setattr(runtime, "current_workspace_id", lambda: learner.workspace)
    monkeypatch.setattr(llm, "get_llm_config", Mock(side_effect=AssertionError("default model")))
    monkeypatch.setattr(llm, "complete", AsyncMock(side_effect=AssertionError("unscoped call")))
    monkeypatch.setattr(factory, "complete_with_config", AsyncMock(return_value="tutor"))
    monkeypatch.setenv("DEEPTUTOR_TUTOR_CHAT", "1")
    monkeypatch.setenv("DEEPTUTOR_TUTOR_MODEL", "launch-only")
    monkeypatch.setenv("DEEPTUTOR_TUTOR_API_KEY", "launcher-key")
    monkeypatch.setenv("DEEPTUTOR_TUTOR_API_BASE", "https://launch.example/v1")
    return learner


def options():
    return runtime.model_state(include_options=True)["options"]


def choose(index=0):
    return runtime.select_model(options()[index]["id"])["model"]["revision"]


def test_launcher_never_selected_and_v1_record_survives(learner):
    with sqlite3.connect(record._storage()) as db:
        db.executescript(record._SCHEMA + "\nPRAGMA user_version=1;")
        record.configure(db, 2, "高二", "等差数列")
        db.execute("INSERT INTO progress(name,mastery,attempts) VALUES('等差数列',67,1)")
    assert not runtime.model_state()["configured"]
    assert [item["name"] for item in options()] == ["课堂助手", "课堂助手（2）"]
    with record.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3
        assert record.profile(db)["grade"] == 2
        assert record.progress(db)["等差数列"]["mastery"] == 67
    with pytest.raises(ValueError, match="选择家教模型"):
        asyncio.run(runtime.complete(prompt="test"))
    with pytest.raises(runtime.ModelChanged):
        runtime.require("")
    llm.get_llm_config.assert_not_called()
    llm.complete.assert_not_awaited()
    factory.complete_with_config.assert_not_awaited()


def test_only_opaque_choice_and_change_id_are_saved(learner):
    revision = choose()
    view = runtime.model_state(include_options=True)
    assert view["model"]["revision"] == revision
    assert view["selected"] == view["options"][0]["id"]
    assert view["model"]["vision"] and len(revision) == 64
    with record.connect() as db:
        saved = dict(db.execute("SELECT * FROM tutor_model").fetchone())
    assert saved["choice"] == view["selected"]
    assert set(saved) == {"id", "choice", "change_id"}
    data = record._storage().read_bytes()
    assert revision.encode() not in data
    for value in ("sk-demo", "host-", "profile-", "internal-", "math-model", "launch.example"):
        assert value not in json.dumps(view)
        assert value.encode() not in data


@pytest.mark.parametrize(
    "name",
    [
        "sk-fake",
        "127.0.0.1:123",
        "model.example",
        "https://example.org/v1",
        "localhost",
        "api_key=n",
    ],
)
def test_model_label_does_not_echo_endpoints_or_keys(learner, name):
    model = learner.profiles[0]["models"][0]
    model["name"] = name
    assert options()[0]["name"] == "math-model"
    model["model"] = name
    assert options()[0]["name"] == "自定义模型"


@pytest.mark.parametrize("field", ["api_key", "base_url", "extra_headers"])
def test_connection_edits_revoke_old_authorization(learner, field):
    revision = choose()
    learner.profiles[0][field] = (
        {"X": "change"} if field == "extra_headers" else "https://new.example/v1"
    )
    with pytest.raises(runtime.ModelChanged):
        runtime.require(revision)
    assert runtime.model_state()["revision"] != revision
    factory.complete_with_config.assert_not_awaited()


def test_disabling_and_reenabling_does_not_resurrect_consent(learner):
    first = choose()
    assert not runtime.select_model("")["model"]["configured"]
    with pytest.raises(runtime.ModelChanged):
        runtime.require(first)
    assert choose() != first
    with pytest.raises(runtime.ModelChanged):
        runtime.require(first)
    assert not runtime.require(choose(1)).vision
    with pytest.raises(ValueError, match="需要支持图片"):
        runtime.require(choose(1), needs_vision=True)


@pytest.mark.parametrize("field", ["workspace", "id"])
def test_unrelated_user_or_workspace_cannot_use_an_existing_choice(learner, field):
    first_id = options()[0]["id"]
    first = choose()
    setattr(learner, field, "other")
    assert not runtime.model_state()["configured"]
    with pytest.raises(runtime.ModelChanged):
        runtime.select_model(first_id)
    with pytest.raises(runtime.ModelChanged):
        runtime.require(first)


def test_nonadmin_can_only_choose_currently_granted_options(learner, monkeypatch):
    learner.is_admin = False
    rows = list_llm_options(learner.catalog)["options"]
    grants = [rows[1]]
    monkeypatch.setattr(model_access, "allowed_llm_options", lambda: {"options": grants})
    assert not runtime.model_state(include_options=True)["admin"]
    assert len(options()) == 1
    revision = choose()
    assert runtime.require(revision).config.base_url == learner.profiles[1]["base_url"]
    grants.clear()
    assert not options()
    assert not runtime.model_state()["configured"]
    with pytest.raises(runtime.ModelChanged):
        runtime.require(revision)


@pytest.mark.parametrize("missing", ["api_key", "provider_only"])
def test_incomplete_profiles_do_not_borrow_another_connection(learner, missing):
    index = 1
    learner.profiles[index][missing] = True if missing == "provider_only" else ""
    with pytest.raises(ValueError, match="模型连接不完整"):
        choose(index)
    assert not runtime.model_state()["configured"]


def test_keyless_local_server_is_supported(learner):
    learner.profiles[0].update(binding="ollama", base_url="http://127.0.0.1:11434", api_key="")
    selected = runtime.require(choose())
    assert selected.config.provider_mode == "local"


def test_catalog_errors_never_disable_local_study(learner, monkeypatch):
    revision = choose()
    monkeypatch.setattr(runtime, "_options", Mock(side_effect=ValueError("private detail")))
    assert not runtime.model_state()["configured"]
    with pytest.raises(ValueError, match="无法读取可用模型") as error:
        runtime.model_state(include_options=True)
    assert "private detail" not in str(error.value)
    with pytest.raises(runtime.ModelChanged):
        runtime.require(revision)
    assert runtime.select_model("")["selected"] == ""


@pytest.mark.asyncio
async def test_concurrent_requests_keep_their_bound_models(learner):
    a = runtime.require(choose(0), needs_vision=True)
    b = runtime.require(choose(1))
    previous = llm_config._SCOPED_LLM_CONFIG.get()

    async def run(binding):
        with runtime.use_model(binding):
            await asyncio.sleep(0)
            assert runtime.current_model() is binding.config
            assert llm_config.get_llm_config() is binding.config
            assert runtime.vision_supported() == binding.vision
            with runtime.use_model(None), pytest.raises(ValueError):
                runtime.current_model()
            assert await runtime.complete(prompt="test", reasoning_effort="low") == "tutor"
        assert llm_config._SCOPED_LLM_CONFIG.get() is previous
        with pytest.raises(ValueError):
            runtime.current_model()

    await asyncio.gather(run(a), run(b))
    calls = factory.complete_with_config.await_args_list
    assert len(calls) == 2
    assert {(call.args[0].base_url, call.args[0].api_key) for call in calls} == {
        (row["base_url"], row["api_key"]) for row in learner.profiles
    }
    for call in calls:
        assert call.args[0].reasoning_effort == "low"
        assert call.kwargs == {"prompt": "test"}
    assert a.config.reasoning_effort is None
    llm.complete.assert_not_awaited()
