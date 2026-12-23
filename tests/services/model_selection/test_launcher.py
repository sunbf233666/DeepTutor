"""The source launcher's temporary chat model stays request-local."""

import copy
import json
import os
from types import SimpleNamespace

import pytest

from deeptutor.services import config
from deeptutor.services.llm import config as llm
from deeptutor.services.llm.exceptions import LLMConfigError
from deeptutor.services.model_selection import (
    LLMSelection,
    apply_llm_selection_to_catalog,
    launcher,
    list_llm_options,
    runtime,
)


@pytest.fixture
def local(monkeypatch):
    catalog = {
        "services": {"llm": {"active_profile_id": None, "active_model_id": None, "profiles": []}}
    }
    owner = SimpleNamespace(is_admin=True)
    service = SimpleNamespace(load=lambda: catalog)
    monkeypatch.setattr(config, "get_model_catalog_service", lambda: service)
    monkeypatch.setattr(launcher, "get_current_user", lambda: owner)
    monkeypatch.setenv("DEEPTUTOR_TUTOR_CHAT", "1")
    monkeypatch.setenv("DEEPTUTOR_TUTOR_API_BASE", "https://test.example/v1")
    monkeypatch.setenv("DEEPTUTOR_TUTOR_MODEL", "gpt-5-example")
    monkeypatch.setenv("DEEPTUTOR_TUTOR_API_KEY", "fake-credential")
    monkeypatch.setattr(llm, "_LLM_CONFIG_CACHE", None)

    def no_saved_model():
        raise LLMConfigError("No saved model")

    monkeypatch.setattr(llm, "_get_llm_config_from_resolver", no_saved_model)
    return owner, catalog


def test_only_public_model_metadata_in_picker_and_validation(local):
    _, catalog = local
    before = copy.deepcopy(catalog)
    view = launcher.chat_catalog(catalog)
    options = list_llm_options(view)
    assert len(options["options"]) == 1
    assert options["options"][0]["model"] == "gpt-5-example"
    assert options["options"][0]["is_active_default"] is True
    requested = {**options["active"], "reasoning_effort": "low"}
    apply_llm_selection_to_catalog(view, requested)
    for result in (view, options):
        text = json.dumps(result)
        assert "fake-credential" not in text and "test.example" not in text
    assert catalog == before
    resolved = runtime.resolve_llm_config_for_selection(requested)
    assert resolved.reasoning_effort == "low"
    assert resolved.model == "gpt-5-example"
    assert resolved.api_format == "openai_responses"
    assert resolved.base_url == "https://test.example/v1"
    assert resolved.api_key == "fake-credential"


def test_default_is_never_cached_or_exported_and_other_users_cannot_select_it(local):
    owner, catalog = local
    before = (os.getenv("OPENAI_API_KEY"), os.getenv("OPENAI_BASE_URL"))
    selected = list_llm_options(launcher.chat_catalog(catalog))["active"]
    assert llm.get_llm_config().model == "gpt-5-example"
    assert runtime.resolve_llm_config_for_selection(None).model == "gpt-5-example"
    assert llm._LLM_CONFIG_CACHE is None
    assert before == (os.getenv("OPENAI_API_KEY"), os.getenv("OPENAI_BASE_URL"))
    owner.is_admin = False
    assert launcher.chat_catalog(catalog) == catalog
    with pytest.raises(LLMConfigError):
        llm.get_llm_config()
    assert launcher.chat_config(LLMSelection.from_payload(selected)) is None
    with pytest.raises(ValueError):
        apply_llm_selection_to_catalog(launcher.chat_catalog(catalog), selected)


def test_saved_model_scope_and_unknown_selection_win(local, monkeypatch):
    _, catalog = local
    requested = list_llm_options(launcher.chat_catalog(catalog))["active"]
    other = LLMSelection("outside", "not-in-launcher")
    assert launcher.chat_config(other) is None
    with pytest.raises(ValueError):
        apply_llm_selection_to_catalog(launcher.chat_catalog(catalog), other)
    native = llm.LLMConfig(model="native", api_key="native-key")
    _, token = runtime.activate_llm_selection(requested)
    scoped = llm.set_scoped_llm_config(native)
    try:
        assert llm.get_llm_config() is native
    finally:
        llm.reset_scoped_llm_config(scoped)
        runtime.reset_llm_selection(token)
    catalog["services"]["llm"]["profiles"].append({"id": "mine", "models": [{"model": "native"}]})
    assert launcher.chat_catalog(catalog) is catalog
    assert launcher.chat_config(LLMSelection.from_payload(requested)) is None
    monkeypatch.setattr(llm, "_get_llm_config_from_resolver", lambda: native)
    assert llm.get_llm_config() is native


def test_no_chat_override_for_normal_startup(local, monkeypatch):
    _, catalog = local
    monkeypatch.delenv("DEEPTUTOR_TUTOR_CHAT")
    assert launcher.chat_catalog(catalog) is catalog
    assert launcher.chat_config() is None
    with pytest.raises(LLMConfigError):
        llm.get_llm_config()
