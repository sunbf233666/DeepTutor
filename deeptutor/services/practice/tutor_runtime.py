"""Only use an account-authorized model that the learner explicitly selected.

The tutor never reads launcher credentials or the process-wide default chat
model. Model options expose opaque handles, a display name and image capability.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from hashlib import sha256
import hmac
import json
import re
from secrets import token_bytes
from typing import TYPE_CHECKING
from uuid import uuid4

from deeptutor.multi_user.context import get_current_user
from deeptutor.services.workspace.context import current_workspace_id

from . import tutor_record as record

if TYPE_CHECKING:
    from deeptutor.services.llm.config import LLMConfig

# A change of connection, credentials, user, workspace or application instance
# invalidates previously granted consent, even with the same public label.
_REVISION_KEY = token_bytes(32)
_LOCAL = {"name": "", "vision": False, "configured": False, "revision": ""}
_UNSAFE_LABEL = re.compile(
    r"://|[\\@?=#&]|(?:^|\W)(?:localhost|sk-|bearer\s|api[_-]?key\b)|"
    r"\b(?:[\w-]+\.)+[a-z]{2,}\b|\b(?:\d{1,3}\.){3}\d{1,3}\b|[A-Za-z0-9_-]{40,}",
    re.I,
)
_STALE = "家教模型已变更或不可用。请刷新模型列表，重新选择模型并确认是否使用 AI。"


class ModelChanged(record.StaleEdit):
    """Consent to a specific model has expired or the selection became unavailable."""


@dataclass(frozen=True, repr=False)
class Binding:
    config: LLMConfig
    vision: bool
    name: str
    id: str

    def public(self, change: str) -> dict:
        identity = json.dumps(
            [
                change,
                self.id,
                self.config.model,
                self.config.binding,
                self.config.effective_url,
                self.config.api_format,
                self.config.api_key,
                self.config.extra_headers,
                self.vision,
            ],
            sort_keys=True,
        ).encode()
        revision = hmac.digest(_REVISION_KEY, identity, "sha256").hex()
        return {"configured": True, "vision": self.vision, "name": self.name, "revision": revision}


_bound: ContextVar[Binding | None] = ContextVar("math_tutor_model", default=None)


def _options() -> list[dict]:
    from deeptutor.multi_user.model_access import allowed_llm_options
    from deeptutor.services.config import get_model_catalog_service
    from deeptutor.services.model_selection import list_llm_options

    # Do not include the launcher's optional temporary chat profile.
    if get_current_user().is_admin:
        return list_llm_options(get_model_catalog_service().load())["options"]
    return allowed_llm_options()["options"]


def _label(row: dict) -> str:
    for field in ("model_name", "model"):
        text = str(row.get(field) or "").strip()
        if (
            text
            and len(text) <= 80
            and text.isprintable()
            and text not in {row.get("model_id"), row.get("profile_id")}
            and not _UNSAFE_LABEL.search(text)
        ):
            return text
    return "自定义模型"


def _choices() -> dict:
    from deeptutor.services.llm.capabilities import supports_vision_declared

    user, workspace = get_current_user().id, current_workspace_id()
    result = {}
    labels = set()
    for row in _options():
        profile, model = row.get("profile_id"), row.get("model_id")
        if not profile or not model or not row.get("model"):
            continue
        uid = sha256(
            json.dumps([user, workspace, profile, model, row["model"]]).encode()
        ).hexdigest()
        label = _label(row)
        name, count = label, 1
        while name in labels:
            count += 1
            name = f"{label}（{count}）"
        labels.add(name)
        vision = supports_vision_declared(
            row.get("declared_vision"), row.get("provider"), row["model"]
        )
        result[uid] = ({"id": uid, "name": name, "vision": vision}, row)
    return result


def _resolve(choice: tuple[dict, dict]) -> Binding:
    from deeptutor.services.config.provider_runtime import resolve_llm_runtime_config
    from deeptutor.services.keypool import primary_api_key
    from deeptutor.services.llm.capabilities import supports_vision_declared
    from deeptutor.services.model_selection.runtime import llm_config_from_resolved

    public, row = choice
    resolved = resolve_llm_runtime_config(
        llm_selection={"profile_id": row["profile_id"], "model_id": row["model_id"]},
        allow_provider_pool=False,
    )
    if resolved.model != row["model"] or not resolved.model:
        raise ValueError(_STALE)
    if resolved.provider_mode != "oauth" and not resolved.effective_url:
        raise ValueError("请先补全所选模型的连接设置。")
    if resolved.provider_mode not in {"local", "oauth"} and primary_api_key(resolved.api_key) in {
        None,
        "",
        "***",
        "no-key",
        "sk-no-key-required",
    }:
        raise ValueError("请先在模型设置中配置所选服务的 API 密钥。")
    vision = supports_vision_declared(
        resolved.capabilities.get("vision"), resolved.binding, resolved.model
    )
    return Binding(llm_config_from_resolved(resolved), vision, public["name"], public["id"])


def _selection() -> tuple[str, str]:
    with record.connect() as db:
        row = db.execute("SELECT choice, change_id FROM tutor_model WHERE id=1").fetchone()
    return (row[0], row[1]) if row else ("", "")


def _view(choices: dict, model: dict, selected: str) -> dict:
    return {
        "admin": get_current_user().is_admin,
        "options": [item[0] for item in choices.values()],
        "model": model,
        "selected": selected,
    }


def model_state(*, include_options: bool = False) -> dict:
    """Keep local learning available even if the account catalog is unavailable."""
    selected, change = _selection()
    choices = {}
    if include_options or selected:
        try:
            choices = _choices()
        except Exception:
            if include_options:
                raise ValueError("无法读取可用模型，请检查模型设置后重新刷新。") from None
    model = dict(_LOCAL)
    if selected in choices:
        try:
            model = _resolve(choices[selected]).public(change)
        except Exception:
            pass  # Deleted, revoked or incomplete connection. Never try a different provider.
    if not include_options:
        return model
    return _view(choices, model, selected if model["configured"] else "")


def select_model(uid: str) -> dict:
    try:
        choices = _choices()
    except Exception:
        if uid:
            raise ValueError("无法读取可用模型，请检查模型设置后重试。") from None
        choices = {}
    change = uuid4().hex
    if uid:
        if uid not in choices:
            raise ModelChanged(_STALE)
        try:
            model = _resolve(choices[uid]).public(change)
        except Exception:
            raise ValueError(
                "模型连接不完整或已失效，请在设置中确认大模型 API、密钥和模型名称，测试通过后再选择。"
            ) from None
    else:
        model = dict(_LOCAL)
    with record.connect(write=True) as db:
        db.execute(
            "INSERT OR REPLACE INTO tutor_model(id,choice,change_id) VALUES(1,?,?)", (uid, change)
        )
    return _view(choices, model, uid)


def require(revision: str, needs_vision: bool = False) -> Binding:
    """Recheck access and destination immediately before each opted-in request."""
    try:
        uid, change = _selection()
        binding = _resolve(_choices()[uid]) if uid and revision else None
        if not binding or binding.public(change)["revision"] != revision:
            raise ValueError
    except Exception:
        raise ModelChanged(_STALE) from None
    if needs_vision and not binding.vision:
        raise ValueError("试卷原图和解答图需要支持图片的模型，请重新选择家教模型。")
    return binding


@contextmanager
def use_model(binding: Binding | None):
    """Scope retries and completion calls to exactly the same resolved choice."""
    from deeptutor.services.llm.config import reset_scoped_llm_config, set_scoped_llm_config

    token = _bound.set(binding)
    scoped = set_scoped_llm_config(binding.config if binding else None)
    try:
        yield
    finally:
        reset_scoped_llm_config(scoped)
        _bound.reset(token)


def current_model() -> LLMConfig:
    binding = _bound.get()
    if not binding:
        raise ValueError("请先在当前学习空间选择家教模型。")
    return binding.config


def vision_supported() -> bool:
    binding = _bound.get()
    return binding.vision if binding else False


async def complete(**kwargs):
    from deeptutor.services.llm.factory import complete_with_config

    selected = current_model()
    effort = kwargs.pop("reasoning_effort", None)
    if effort is not None:
        selected = selected.model_copy(update={"reasoning_effort": effort})
    return await complete_with_config(selected, **kwargs)
