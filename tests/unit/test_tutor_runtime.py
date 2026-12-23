"""Only the locally configured tutor can use the launcher's model."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from deeptutor.services import llm
from deeptutor.services.llm import factory
from deeptutor.services.model_selection import launcher
from deeptutor.services.practice import tutor_runtime as runtime


@pytest.fixture
def local(monkeypatch):
    monkeypatch.setenv("DEEPTUTOR_TUTOR_MODEL", "example")
    monkeypatch.setenv("DEEPTUTOR_TUTOR_API_KEY", "test-only")
    monkeypatch.setenv("DEEPTUTOR_TUTOR_API_BASE", "https://model.example/v1/")
    monkeypatch.setenv("OPENAI_API_KEY", "untouched")
    user = SimpleNamespace(is_admin=True)
    monkeypatch.setattr(launcher, "get_current_user", lambda: user)
    monkeypatch.setattr(llm, "get_llm_config", lambda: "default")
    monkeypatch.setattr(llm, "complete", AsyncMock(return_value="native"))
    monkeypatch.setattr(factory, "complete_with_config", AsyncMock(return_value="tutor"))
    return user


def test_process_only_config(local):
    import os

    assert asyncio.run(runtime.complete(prompt="test", reasoning_effort="low")) == "tutor"
    config = factory.complete_with_config.await_args.args[0]
    assert config.api_format == "openai_responses"
    assert config.model == "example"
    assert config.base_url == "https://model.example/v1"
    assert config.reasoning_effort == "low"
    assert factory.complete_with_config.await_args.kwargs == {"prompt": "test"}
    assert os.environ["OPENAI_API_KEY"] == "untouched"
    llm.complete.assert_not_awaited()


@pytest.mark.parametrize("admin", [True, False])
def test_native_model_without_override_or_for_other_user(local, admin, monkeypatch):
    local.is_admin = admin
    if admin:
        monkeypatch.delenv("DEEPTUTOR_TUTOR_MODEL")
    assert runtime.current_model() == "default"
    assert asyncio.run(runtime.complete(prompt="test")) == "native"
    factory.complete_with_config.assert_not_awaited()


@pytest.mark.parametrize(
    "url",
    [
        "",
        "file:///tmp",
        "http://example.test",
        "https://user@example.test",
        "https://example.test/?key=1",
        "https://example.test/#fragment",
    ],
)
def test_invalid_configuration_rejected(local, monkeypatch, url):
    monkeypatch.setenv("DEEPTUTOR_TUTOR_API_BASE", url)
    with pytest.raises(ValueError):
        asyncio.run(runtime.complete(prompt="test"))
    factory.complete_with_config.assert_not_awaited()
    llm.complete.assert_not_awaited()
