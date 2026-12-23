"""An optional, process-only model for the local math tutor.

The launcher resolves the chosen provider. The browser cannot supply a model,
URL or credential. Ordinary workspaces keep their existing DeepTutor model.
"""

from __future__ import annotations

import os
from urllib.parse import urlsplit

from deeptutor.multi_user.context import get_current_user


def _override():
    if not get_current_user().is_admin:
        return None
    model = os.environ.get("DEEPTUTOR_TUTOR_MODEL", "").strip()
    if not model:
        return None
    from deeptutor.services.llm import LLMConfig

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
        raise ValueError("数学家教的模型服务配置不完整。")
    return LLMConfig(
        binding="openai",
        provider_name="openai",
        api_format="openai_responses",
        model=model,
        base_url=base,
        api_key=key,
    )


def current_model():
    from deeptutor.services.llm import get_llm_config

    return _override() or get_llm_config()


async def complete(**kwargs):
    from deeptutor.services import llm
    from deeptutor.services.llm.factory import complete_with_config

    override = _override()
    if override is None:
        return await llm.complete(**kwargs)
    # This avoids changing the process-global OpenAI environment or using
    # another account's failover chain. There is no credential in the vault.
    effort = kwargs.pop("reasoning_effort", None)
    if effort is not None:
        override = override.model_copy(update={"reasoning_effort": effort})
    return await complete_with_config(override, **kwargs)
