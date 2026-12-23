"""Incremental, per-learner Obsidian vaults.

The caller supplies a dedicated, server-owned directory and current learner
state, never a browser-supplied path. Only the text *after* the last generated
heading belongs to the student. This also covers DeepTutor's obsidian_append.
The hidden manifest stores fingerprints, not a second copy of private notes.
Retired pages are kept locally in case the learner returns to a previous grade.
"""

from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import stat
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from deeptutor.services.file_io import atomic_write_json
from deeptutor.services.session.migration_lock import exclusive_lock

from .tutor_vault_pages import CANVAS, ENTRY, NOTES, label, study_pages

_STATE = ".deeptutor-vault.json"
_LOCK = ".deeptutor-vault.lock"
_MAX_BYTES = 512 * 1024


def _digest(text: str) -> str:
    return sha256(text.encode()).hexdigest()


def _check(path: Path, *, directory: bool = False) -> bool:
    """Do not follow symbolic links, Windows junctions or multiply linked files."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        or (directory and not stat.S_ISDIR(info.st_mode))
        or (not directory and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1))
    ):
        raise ValueError("学生笔记库包含链接或异常文件，请先检查目录。")
    return True


def _target(root: Path, rel: str) -> Path:
    if rel in {ENTRY, CANVAS}:
        return root / rel
    folder, _, name = rel.partition("/")
    if folder not in {"章节", "知识点"} or not name.endswith(".md"):
        raise ValueError("学生笔记清单中的文件名无效。")
    label(name[:-3])
    _check(root / folder, directory=True)
    return root / folder / name


def _read(path: Path) -> str | None:
    if not _check(path):
        return None
    with path.open("rb") as handle:
        data = handle.read(_MAX_BYTES + 1)
    if len(data) > _MAX_BYTES:
        raise ValueError(f"笔记 {path.name} 过大，请将附件另存为单独文件。")
    try:
        return data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeDecodeError as exc:
        raise ValueError(f"请将 {path.name} 保存为 UTF-8 格式后重试。") from exc


@contextmanager
def _vault(root: Path, *, create: bool = False):
    root = Path(root).absolute()
    try:
        for parent in [*reversed(root.parents), root]:
            _check(parent, directory=True)
        if create:
            root.mkdir(parents=True, exist_ok=True)
        if not root.is_dir() or (not create and not _check(root / _STATE)):
            raise ValueError("请先在 DeepTutor 生成学生笔记库。")
        if not _check(root / _STATE) and any(root.iterdir()) and not _check(root / _LOCK):
            raise ValueError("学生笔记库不是空目录，已保留原文件。请选择独立目录。")
        _check(root / _LOCK)
        with exclusive_lock(root / _LOCK):
            raw = _read(root / _STATE)
            if raw is None and any(p.name != _LOCK for p in root.iterdir()):
                raise ValueError("学生笔记库不是空目录，已保留原文件。请选择独立目录。")
            try:
                state = json.loads(raw) if raw is not None else {"pages": {}, "active": []}
                if (
                    not isinstance(state, dict)
                    or not isinstance(state.get("pages"), dict)
                    or not isinstance(state.get("active"), list)
                    or not all(isinstance(v, dict) for v in state["pages"].values())
                    or not all(isinstance(k, str) and k in state["pages"] for k in state["active"])
                ):
                    raise ValueError
            except (ValueError, RecursionError) as exc:
                raise ValueError("学生笔记清单已损坏，请先备份笔记再检查清单。") from exc
            if raw is None:
                # Mark ownership before creating any page. An interrupted first
                # export can then safely retry without adopting another vault.
                atomic_write_json(root / _STATE, state)
            yield root, state
    except OSError as exc:
        raise ValueError("无法访问学生笔记库，请检查文件权限并稍后重试。") from exc


def _publish(path: Path, before: str | None, after: str) -> bool:
    """Compare again after staging, just before the atomic rename."""
    if before == after:
        return True
    raw = after.encode()
    if len(raw) > _MAX_BYTES:
        raise ValueError("学生笔记过大，请减少单页内容后重试。")
    path.parent.mkdir(exist_ok=True)
    stage = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            stage = Path(handle.name)
            handle.write(raw)
        _check(path.parent, directory=True)
        if _read(path) != before:
            return False
        stage.replace(path)
        return True
    finally:
        if stage:
            stage.unlink(missing_ok=True)


def _parts(text: str) -> tuple[str, str]:
    header, mark, note = text.partition(NOTES)
    if not mark:
        raise ValueError("请恢复知识点页末的「## 我的补充」标题，再读取笔记。")
    note = note.strip()
    if len(note) > 4000 or "\0" in note:
        raise ValueError("单个知识点的补充笔记最多 4000 字，且不能含空字符。")
    return _digest(header), note


def _separate_properties(text: str, record: dict) -> tuple[str, str]:
    """Keep trailing user properties verbatim without parsing student YAML.

    Obsidian and DeepTutor's set_property append keys just before the closing
    fence. Only the original prefix and body participate in the template hash.
    """
    size = record.get("metadata")
    if not isinstance(size, int) or size <= 0:
        return text, ""
    fields, end, body = text.partition("\n---\n")
    extra = fields[size:]
    if not end or not extra.startswith("\n"):
        return text, ""
    return fields[:size] + end + body, extra


def _layout_only(current: str, new: str) -> bool:
    """A student can move/resize cards without introducing a new file or URL."""
    try:
        old = json.loads(current)
        fresh = json.loads(new)
        positions = {node["id"]: node for node in fresh["nodes"]}
        for node in old["nodes"]:
            expected = positions[node["id"]]
            for field in ("x", "y", "width", "height"):
                if type(node[field]) not in (int, float):
                    return False
                node[field] = expected[field]
        for canvas in (old, fresh):
            for key in ("nodes", "edges"):
                canvas[key].sort(key=lambda item: item["id"])
        return old == fresh
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        return False


def export_vault(root: Path, profile: dict, topics: list[dict], app_url: str) -> dict:
    """Refresh managed pages only. Keep local edits and report their relative names.

    skipped: local note changed, ready for read_notes. conflicts: both sides
    changed, a generated section changed, or a filename was taken by another file.
    """
    files = study_pages(profile, topics, app_url)
    skipped, conflicts = [], []
    with _vault(root, create=True) as (root, state):
        pages = dict(state["pages"])
        active = []
        for rel, new in files.items():
            path = _target(root, rel)
            before = _read(path)
            previous = pages.get(rel, {})
            current, extra = _separate_properties(before, previous) if before else (before, "")
            new = new.replace("\r\n", "\n").replace("\r", "\n")
            generated = _digest(new)
            if rel == CANVAS and current and current != new and _layout_only(current, new):
                new = current
            record = {"file": _digest(new)}
            if rel == CANVAS:
                record["generated"] = generated
            else:
                record["metadata"] = new.index("\n---\n")
            if rel.startswith("知识点/"):
                header, app = _parts(new)
                record.update(header=header, note=_digest(app))
                if current is not None and current != new:
                    if NOTES not in current or not previous:
                        conflicts.append(rel)
                        continue
                    try:
                        actual_header, local = _parts(current)
                    except ValueError:
                        conflicts.append(rel)
                        continue
                    if actual_header != previous.get("header"):
                        conflicts.append(rel)
                        continue
                    if local != app and _digest(local) != previous.get("note"):
                        if _digest(app) == previous.get("note"):
                            skipped.append(rel)
                        else:
                            conflicts.append(rel)
                        continue
                    if local == app:
                        # read_notes compares trimmed text. When refreshing a
                        # lesson or its mistakes, preserve the student's exact
                        # indentation and blank lines after the note marker.
                        new = new.partition(NOTES)[0] + NOTES + current.partition(NOTES)[2]
                        record["file"] = _digest(new)
            elif (
                current is not None
                and current != new
                and _digest(current) != previous.get("generated", previous.get("file"))
            ):
                # In particular, keep custom Canvas layouts.
                conflicts.append(rel)
                continue
            if extra:
                boundary = record["metadata"]
                new = new[:boundary] + extra + new[boundary:]
            if not _publish(path, before, new):
                conflicts.append(rel)
                continue
            active.append(rel)
            pages[rel] = record
        updated = {"pages": pages, "active": active, "incomplete": bool(skipped or conflicts)}
        if updated != state:
            atomic_write_json(root / _STATE, updated)
        return {
            "count": len(topics),
            "path": str(root),
            "entry": ENTRY,
            "canvas": CANVAS,
            "skipped": skipped,
            "conflicts": conflicts,
        }


def read_notes(
    root: Path, topics: list[dict], *, conflicts: dict[str, str] | None = None
) -> dict[str, str]:
    """Compute local edits without mutating the DB, manifest or any study page.

    Compare against both the exported baseline and the latest DB value. Apply
    the returned changes in the same learner transaction that read the topics.
    Re-export after committing to acknowledge the new baseline.

    With a conflicts mapping, skip individual editing conflicts and collect
    their messages by relative filename. Unsafe or unreadable paths and a bad
    manifest always stop the import, even when partial sync is requested.
    """
    changes = {}
    with _vault(root) as (root, state):
        for topic in topics:
            name = label(topic["name"])
            rel = f"知识点/{name}.md"
            record = state["pages"].get(rel)
            if not record:
                continue
            text = _read(_target(root, rel))
            if text is None:
                continue  # deleting a file never deletes a learner's DB note
            managed, _ = _separate_properties(text, record)
            try:
                header, local = _parts(managed)
                app = (topic.get("note") or "").replace("\r\n", "\n").replace("\r", "\n").strip()
                if local == app or _digest(local) == record.get("note"):
                    continue
                if header != record.get("header"):
                    raise ValueError(f"「{name}」的生成区域有修改，请先恢复并将补充内容放在页末。")
                if _digest(app) != record.get("note"):
                    raise ValueError(f"「{name}」两端都有修改。请手动合并到同一版本后重试。")
            except ValueError as exc:
                if conflicts is None:
                    raise
                conflicts[rel] = str(exc)
                continue
            changes[name] = local
    return changes


def zip_vault(root: Path) -> bytes:
    """Package only exact, active exports. No settings, personal files or history."""
    data = BytesIO()
    with _vault(root) as (root, state), ZipFile(data, "w", compression=ZIP_DEFLATED) as archive:
        if state.get("incomplete") or not {ENTRY, CANVAS}.issubset(state["active"]):
            raise ValueError("学生笔记库有未同步的修改，请先合并笔记再下载。")
        for rel in state["active"]:
            text = _read(_target(root, rel))
            record = state["pages"][rel]
            managed, _ = _separate_properties(text or "", record)
            if text is None or _digest(managed) != record.get("file"):
                raise ValueError("笔记已修改，请先同步后再下载。")
            archive.writestr(rel, managed)
    return data.getvalue()
