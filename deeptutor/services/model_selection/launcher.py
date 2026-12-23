"""Opt-in, admin-only Responses model from the local source launcher.

Only public names and IDs enter the picker. Neither a settings edit nor a
request may redirect provider credentials to a client-supplied endpoint.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from deeptutor.multi_user.context import get_current_user

if TYPE_CHECKING:
    from deeptutor.services.llm.config import LLMConfig

    from .llm import LLMSelection

_PROFILE = "local-launcher-responses"
_MODEL = "local-launcher-active"


def launcher_config() -> LLMConfig | None:
    model = os.environ.get("DEEPTUTOR_TUTOR_MODEL", "").strip()
    if not model or not get_current_user().is_admin:
        return None
    from deeptutor.services.llm.config import LLMConfig

    base = os.environ.get("DEEPTUTOR_TUTOR_API_BASE", "").strip().rstrip("/")
    key = os.environ.get("DEEPTUTOR_TUTOR_API_KEY")
    url = urlsplit(base)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.password is not None
        or url.query
        or url.fragment
        or not key
    ):
        raise ValueError("本次启动的模型服务配置不完整。")
    return LLMConfig(
        binding="openai",
        provider_name="openai",
        api_format="openai_responses",
        model=model,
        base_url=base,
        api_key=key,
    )


def _chat_enabled() -> bool:
    return os.environ.get("DEEPTUTOR_TUTOR_CHAT") == "1" and get_current_user().is_admin


def _empty(catalog: dict) -> bool:
    service = catalog.get("services", {}).get("llm", {})
    return not service.get("active_model_id") and not any(
        profile.get("models")
        for profile in service.get("profiles", [])
        if isinstance(profile, dict)
    )


def chat_catalog(catalog: dict) -> dict:
    """A read-only view for chat selection validation and the redacted picker."""
    if not _chat_enabled() or not _empty(catalog):
        return catalog
    config = launcher_config()
    if not config:
        return catalog
    chat = {
        "active_profile_id": _PROFILE,
        "active_model_id": _MODEL,
        "profiles": [
            {
                "id": _PROFILE,
                "name": "本次启动 · Codex API",
                "binding": "openai",
                "models": [{"id": _MODEL, "model": config.model}],
            }
        ],
    }
    return {**catalog, "services": {**catalog.get("services", {}), "llm": chat}}


def chat_config(selection: LLMSelection | None = None) -> LLMConfig | None:
    """Resolve at the point of use, outside the process-wide settings cache."""
    if not _chat_enabled():
        return None
    if selection and (selection.profile_id, selection.model_id) != (_PROFILE, _MODEL):
        return None
    from deeptutor.services.config import get_model_catalog_service

    if not _empty(get_model_catalog_service().load()):
        return None
    config = launcher_config()
    if config and selection and selection.reasoning_effort:
        return config.model_copy(update={"reasoning_effort": selection.reasoning_effort})
    return config
