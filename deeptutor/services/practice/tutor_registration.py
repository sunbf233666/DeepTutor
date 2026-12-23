"""Optional, workspace-local registration of an explicitly generated study vault."""

from __future__ import annotations

import json
from pathlib import Path

from deeptutor.services.path_service import get_path_service

from .tutor_vault import ENTRY, _check, _vault

_NAME = "数学学习库"


def vault_root() -> Path:
    """The study vault always belongs to the active user and content workspace."""
    paths = get_path_service()
    workspace = paths.get_workspace_dir()
    # PathService resolves 'user' eagerly. Check the original location too,
    # before export, so a redirected directory cannot escape this account.
    _check(paths.workspace_root / "user", directory=True)
    if not workspace.is_relative_to(paths.workspace_root):
        raise ValueError("无法访问当前用户的学习目录。")
    return workspace / "learning" / "math-tutor" / _NAME


def _check_tree(folder: Path) -> None:
    # Obsidian tools can read other notes besides the files in our manifest.
    for item in folder.iterdir():
        directory = item.is_dir()
        if _check(item, directory=directory) and directory:
            _check_tree(item)


def _catalog_names(path: Path) -> set[str]:
    # The KB manager can fall back to an empty catalog on read errors. Never
    # persist that fallback over a damaged or unreadable student catalog.
    if not _check(path):
        return set()
    entries = json.loads(path.read_text(encoding="utf-8"))["knowledge_bases"]
    if not isinstance(entries, dict) or not all(isinstance(v, dict) for v in entries.values()):
        raise ValueError("Invalid knowledge catalog")
    return set(entries)


def register_study_vault(root: Path) -> str | None:
    """Connect an existing export without indexing or changing the default KB.

    This optional integration must not fail a successful lesson setup or expose
    local filesystem details to the browser.
    """
    try:
        from deeptutor.modules.catalog import module_enabled

        if not module_enabled("knowledge") or root != vault_root():
            return None

        from deeptutor.knowledge.kb_types import OBSIDIAN_KB_TYPE
        from deeptutor.knowledge.naming import validate_knowledge_base_name
        from deeptutor.multi_user.knowledge_access import _assigned_admin_names, current_kb_manager
        from deeptutor.multi_user.learning_access import current_learning_policy
        from deeptutor.services.rag.linked_kb import assert_path_allowed
        from deeptutor.services.workspace.context import current_workspace_id, get_workspace_scope
        from deeptutor.services.workspace.kb_move import _shared_grants
        from deeptutor.services.workspace.knowledge import (
            library_request,
            move_aliases,
            qualified_kb_id,
        )
        from deeptutor.services.workspace.resources import current_resources

        scope = get_workspace_scope()
        if (
            library_request.get()
            or (scope and scope.archived)
            or current_learning_policy() is not None
        ):
            return None
        paths = get_path_service()
        if assert_path_allowed(str(root)) != root:
            return None
        with _vault(root) as (_, state):
            if state.get("incomplete") or ENTRY not in state["active"] or not _check(root / ENTRY):
                return None
            _check_tree(root)

        selected = current_resources().knowledge_bases
        granted = _assigned_admin_names()
        workspace_id = current_workspace_id()
        base = paths.get_knowledge_bases_root()
        _check(base, directory=True)
        _check(base / "kb_config.lock")
        catalog = base / "kb_config.json"
        _catalog_names(catalog)
        manager = current_kb_manager()
        if manager.base_dir != base:
            return None
        with manager.catalog_transaction() as config:
            entries = config["knowledge_bases"]
            if _catalog_names(catalog) != set(entries):
                return None
            redirects = move_aliases()
            for name, meta in entries.items():
                if (
                    meta.get("type") != OBSIDIAN_KB_TYPE
                    or Path(meta.get("vault_path") or "") != root
                ):
                    continue
                ref = qualified_kb_id(name, workspace_id)
                if (
                    name in granted
                    or ref in redirects
                    or (selected is not None and ref not in selected)
                ):
                    return None
                return name if validate_knowledge_base_name(name) == name else None

            # A scoped selection is not permission to create a KB or rewrite
            # the selection, even if a formerly selected ID is now unused.
            if selected is not None:
                return None
            for i in range(1, 1001):
                name = _NAME if i == 1 else f"{_NAME} {i}"
                if (
                    name in entries
                    or name in granted
                    or qualified_kb_id(name, workspace_id) in redirects
                    or (base / name).exists()
                    or (base / name).is_symlink()
                    # Do not give a stale admin grant access to new notes.
                    or (not workspace_id and _shared_grants(name))
                ):
                    continue
                manager.register_obsidian_vault(
                    name, str(root), description="数学家教的个人学习地图、知识点和笔记"
                )
                return name
    except Exception:
        # Missing optional module, denied path or unavailable local catalog.
        return None
    return None
