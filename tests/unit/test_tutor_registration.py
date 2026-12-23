"""Register real pointer KBs in temporary workspaces without loading private settings."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import pytest

from deeptutor.knowledge import manager
from deeptutor.modules import catalog
from deeptutor.multi_user import knowledge_access, learning_access
from deeptutor.services import pocketbase_client
from deeptutor.services.path_service import PathService
from deeptutor.services.practice import tutor_registration as registration
from deeptutor.services.practice import tutor_vault
from deeptutor.services.rag import embedding_signature
from deeptutor.services.workspace import kb_move, knowledge, resources
from deeptutor.services.workspace.context import WorkspaceScope, workspace_context

NAME = "数学学习库"
register = registration.register_study_vault


def export(root):
    tutor_vault.export_vault(
        root, {"grade": "高二", "goal": ""}, [], "http://127.0.0.1:3785/learning/tutor"
    )
    return root


def use_paths(monkeypatch, paths):
    monkeypatch.setattr(registration, "get_path_service", lambda: paths)
    monkeypatch.setattr(knowledge_access, "get_current_path_service", lambda: paths)


@pytest.fixture
def alice(tmp_path, monkeypatch):
    paths = PathService(workspace_root=tmp_path / "alice")
    use_paths(monkeypatch, paths)
    monkeypatch.setenv("DEEPTUTOR_LINKED_FOLDER_ROOTS", str(tmp_path))
    monkeypatch.setattr(catalog, "module_enabled", lambda name: name == "knowledge")
    monkeypatch.setattr(pocketbase_client, "is_pocketbase_enabled", lambda: False)
    monkeypatch.setattr(embedding_signature, "signature_from_embedding_config", lambda: None)
    monkeypatch.setattr(manager, "_reconcile_embedding_flags", lambda *_: False)
    monkeypatch.setattr(knowledge_access, "_manager_for", manager.KnowledgeBaseManager)
    monkeypatch.setattr(knowledge_access, "_assigned_admin_names", set)
    monkeypatch.setattr(learning_access, "current_learning_policy", lambda: None)
    monkeypatch.setattr(kb_move, "_shared_grants", lambda _: [])
    monkeypatch.setattr(knowledge, "move_aliases", dict)
    monkeypatch.setattr(knowledge, "workspace_id_for_kb_base_dir", lambda _: "")
    monkeypatch.setattr(resources, "current_resources", resources.WorkspaceResources)
    root = export(registration.vault_root())
    assert root == paths.get_workspace_dir() / "learning" / "math-tutor" / NAME
    return root, paths.get_knowledge_bases_root() / "kb_config.json"


def entries(path):
    return json.loads(path.read_text(encoding="utf-8"))["knowledge_bases"]


def test_native_pointer_and_concurrent_repeat(alice):
    root, path = alice
    before = (root / tutor_vault.ENTRY).read_bytes()
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(register, [root] * 4)) == [NAME] * 4
    data = entries(path)
    assert list(data) == [NAME]
    assert data[NAME]["type"] == "obsidian"
    assert data[NAME]["status"] == "ready"
    assert Path(data[NAME]["vault_path"]) == root
    assert not (path.parent / NAME).exists()
    assert (root / tutor_vault.ENTRY).read_bytes() == before
    prior = path.read_bytes()
    assert register(root) == NAME
    assert path.read_bytes() == prior


def test_respect_renamed_vault_and_scoped_selection(alice, monkeypatch):
    root, path = alice
    knowledge_access.current_kb_manager().register_obsidian_vault("我的笔记", str(root))
    with workspace_context(WorkspaceScope("w", path.parent, path.parent)):
        selected = resources.WorkspaceResources(knowledge_bases=["account:kb:我的笔记"])
        monkeypatch.setattr(resources, "current_resources", lambda: selected)
        assert register(root) is None
        selected.knowledge_bases = ["workspace:w:kb:我的笔记"]
        assert register(root) == "我的笔记"
    assert list(entries(path)) == ["我的笔记"]


def test_no_shadowing_other_vault_grants_moves_or_unregistered_folders(
    alice, tmp_path, monkeypatch
):
    root, path = alice
    private = tmp_path / "private"
    private.mkdir()
    kb = knowledge_access.current_kb_manager()
    original = kb.register_obsidian_vault(NAME, str(private))
    monkeypatch.setattr(knowledge_access, "_assigned_admin_names", lambda: {NAME + " 2"})
    monkeypatch.setattr(
        knowledge, "move_aliases", lambda: {"account:kb:数学学习库 3": "account:kb:x"}
    )
    (path.parent / (NAME + " 4")).mkdir()
    assert register(root) == NAME + " 5"
    assert entries(path)[NAME] == original
    assert list(private.iterdir()) == []


def test_accounts_have_independent_vaults_and_catalogs(alice, tmp_path, monkeypatch):
    root, path = alice
    paths = PathService(workspace_root=tmp_path / "bob")
    use_paths(monkeypatch, paths)
    assert register(root) is None
    bob = export(registration.vault_root())
    assert bob != root
    assert register(bob) == NAME
    assert not path.exists()
    assert Path(entries(paths.get_knowledge_bases_root() / path.name)[NAME]["vault_path"]) == bob


def test_stale_admin_grant_does_not_expose_new_private_notes(alice, monkeypatch):
    root, path = alice
    monkeypatch.setattr(kb_move, "_shared_grants", lambda name: ["other"] if name == NAME else [])
    assert register(root) == NAME + " 2"
    assert list(entries(path)) == [NAME + " 2"]


def test_refuse_pre_resolved_user_directory_outside_workspace(tmp_path, monkeypatch):
    paths = PathService(workspace_root=tmp_path / "local")
    use_paths(monkeypatch, paths)
    # Simulate the result of eager path resolution through a symlink on
    # systems where creating real directory symlinks requires extra rights.
    monkeypatch.setattr(paths, "get_workspace_dir", lambda: tmp_path / "private")
    with pytest.raises(ValueError, match="当前用户"):
        registration.vault_root()
    assert not (tmp_path / "private").exists()


@pytest.mark.parametrize(
    "denial", ["disabled", "restricted", "selection", "allowlist", "error", "archived", "library"]
)
def test_denied_registration_keeps_notes_and_never_discloses_path(
    alice, tmp_path, monkeypatch, caplog, denial
):
    root, path = alice
    if denial == "disabled":
        monkeypatch.setattr(catalog, "module_enabled", lambda _: False)
    elif denial == "restricted":
        monkeypatch.setattr(learning_access, "current_learning_policy", dict)
    elif denial == "selection":
        monkeypatch.setattr(
            resources,
            "current_resources",
            lambda: resources.WorkspaceResources(knowledge_bases=["account:kb:数学学习库"]),
        )
    elif denial == "allowlist":
        monkeypatch.setenv("DEEPTUTOR_LINKED_FOLDER_ROOTS", str(tmp_path / "elsewhere"))
    elif denial == "error":

        def denied():
            raise PermissionError(str(root))

        monkeypatch.setattr(knowledge_access, "current_kb_manager", denied)
    prior = (root / tutor_vault.ENTRY).read_bytes()
    token = knowledge.library_request.set(denial == "library")
    try:
        with workspace_context(
            WorkspaceScope("", tmp_path, tmp_path, archived=denial == "archived")
        ):
            assert register(root) is None
    finally:
        knowledge.library_request.reset(token)
    assert (root / tutor_vault.ENTRY).read_bytes() == prior
    assert not path.exists()
    assert str(root) not in caplog.text


@pytest.mark.parametrize("invalid", ["catalog", "manifest", "entry", "private_link", "config_link"])
def test_fail_closed_on_damaged_or_redirected_data(alice, tmp_path, invalid):
    root, path = alice
    path.parent.mkdir()
    private = tmp_path / "other.md"
    private.write_bytes(b'{"knowledge_bases":{}}')
    if invalid == "catalog":
        path.write_bytes(b"{broken")
    elif invalid == "manifest":
        (root / ".deeptutor-vault.json").write_bytes(b"{}")
    elif invalid == "entry":
        (root / tutor_vault.ENTRY).unlink()
    elif invalid == "private_link":
        (root / "more").mkdir()
        (root / "more" / "secret.md").hardlink_to(private)
    else:
        path.hardlink_to(private)
    before = path.read_bytes() if path.exists() else None
    assert register(root) is None
    assert (path.read_bytes() if path.exists() else None) == before
    assert private.read_bytes() == b'{"knowledge_bases":{}}'
