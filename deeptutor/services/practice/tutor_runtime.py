"""An optional, process-only model for the local math tutor.

The launcher resolves the chosen provider. The browser cannot supply a model,
URL or credential. Ordinary workspaces keep their existing DeepTutor model.
"""

from __future__ import annotations

from deeptutor.services.model_selection.launcher import launcher_config


def current_model():
    from deeptutor.services.llm import get_llm_config

    return launcher_config() or get_llm_config()


async def complete(**kwargs):
    from deeptutor.services import llm
    from deeptutor.services.llm.factory import complete_with_config

    override = launcher_config()
    if override is None:
        return await llm.complete(**kwargs)
    # This avoids changing the process-global OpenAI environment or using
    # another account's failover chain. There is no credential in the vault.
    effort = kwargs.pop("reasoning_effort", None)
    if effort is not None:
        override = override.model_copy(update={"reasoning_effort": effort})
    return await complete_with_config(override, **kwargs)
