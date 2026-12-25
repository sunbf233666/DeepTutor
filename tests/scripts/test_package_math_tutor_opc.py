"""Exercise the submission builder only in disposable, isolated Git repositories."""

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
from zipfile import ZipFile

from PIL import Image
import pytest

from scripts import package_math_tutor_opc as opc

ENTRY = "examples/math-tutor-opc/index.html"
MODIFIED = "web/lib/practice-api.ts"
UNCHANGED = "web/vendor/thinking-orbs/LICENSE"
EXCLUDED = (
    ".env",
    ".env.example",
    ".codex/config.toml",
    "data/user/settings/models.json",
    "data/user/profile.json",
    "data/user/secrets.json",
    "data/student/attempts.sqlite3",
    "web/.env.local",
    "web/.next/server/preview.js",
    "web/public/brand/old-profile.png",
    "web/components/learning/tutor/TutorPage - Copy.tsx",
    "web/lib/keys.ts",
    "web/lib/settings.json",
    "deeptutor/services/practice/tutor_bank_backup.py",
    "deeptutor/services/llm/models.json",
    "deeptutor/config/credentials.yaml",
    "tests/unit/test_tutor_bank_copy.py",
    "tests/fixtures/real_results.json",
    "assets/figs/screenshot.png",
    "apps/desktop/installer.exe",
    "docs/media/demo.mp4",
    "examples/other/index.html",
    "教材资源/高考数学.pdf",
)


def git(root: Path, *args: str) -> str:
    run = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "-c", "core.hooksPath=disabled", *args],
        cwd=root,
        capture_output=True,
    )
    assert run.returncode == 0, run.stderr.decode("utf-8", "replace")
    return run.stdout.decode().strip()


def snapshot(root: Path, files: dict[str, bytes]) -> str:
    for name, contents in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
    git(root, "add", "-f", "--all")
    git(root, "commit", "--no-gpg-sign", "-qm", "Synthetic test snapshot")
    return git(root, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for name in list(os.environ):
        if name.upper().startswith("GIT_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    root = tmp_path / "测试项目" / "DeepTutor"
    root.mkdir(parents=True)
    git(root, "init", "--quiet")
    git(root, "config", "user.name", "Test")
    git(root, "config", "user.email", "test@example.invalid")
    upstream = snapshot(
        root,
        {
            **{name: b"approved" for name in opc.REQUIRED - opc.TUTOR},
            UNCHANGED: b"vendor license",
            MODIFIED: b"upstream",
            "web/public/provider-icons/llama-BRAND-USAGE.txt": b"source",
            "web/public/provider-icons/llama-cpp.svg": b"<svg/>",
            "web/app/layout.tsx": b"web source",
            "web/lib/data/profile.json": b"excluded",
            "deeptutor/learning/tests/test_other.py": b"excluded",
            "deeptutor/services/practice/__init__.py": b"",
        },
    )
    generator = (opc.ROOT / opc.GENERATOR).read_bytes().replace(b"\r\n", b"\n")
    snapshot(
        root,
        {
            **{name: b"new" for name in opc.TUTOR - opc.COVERS.keys()},
            opc.GENERATOR: generator,
            MODIFIED: b"changed",
            "deeptutor/services/practice/tutor_bank.py": b"source",
            **{name: b"private test sentinel" for name in EXCLUDED},
        },
    )
    # The synthetic "new" modules are not executable course sources. Test
    # the real isolated builder separately below, never execute the fixture.
    monkeypatch.setattr(
        opc, "_handbook", lambda *args: {opc.HANDBOOK: b"<!doctype html><p>offline book</p>"}
    )
    monkeypatch.setattr(opc, "UPSTREAM", upstream)
    monkeypatch.setattr(opc, "ROOT", root)
    return root


def add_covers(root: Path):
    return snapshot(
        root,
        {
            ENTRY: "<!doctype html><p>数学家教</p>".encode(),
            "docs-for-dev/math-tutor-references.zh-CN.md": "# 书目".encode(),
            "scripts/resources/math_tutor_demo.zh-CN.html": b"<!doctype html>Demo",
            "docs-for-dev/math-tutor-creation.zh-CN.md": "# 创作过程".encode(),
            "docs-for-dev/math-tutor-submission.zh-CN.md": "# 使用说明".encode(),
            "docs-for-dev/math-tutor-description.zh-CN.txt": "介绍".encode(),
        },
    )


def test_reproduction_checks_every_entry_and_ignores_checkout_edits(repo, tmp_path):
    commit = add_covers(repo)
    out = tmp_path / "参赛材料"
    first = opc.package(repo, out)
    assert first == out / "基于DeepTutor的AI家教.zip"
    # The working directory, index, sibling student data and model config are not inputs.
    (repo / ENTRY).write_bytes(b"private test sentinel")
    (repo / MODIFIED).write_bytes(b"local edits")
    (repo / opc.GENERATOR).write_text("raise RuntimeError('must not run')", encoding="utf-8")
    git(repo, "add", "--all")
    (repo / "web/public/student.jpg").write_bytes(b"private test sentinel")
    existing = repo.parent / opc.SAMPLES / "第一题示例解答.jpg"
    existing.parent.mkdir(parents=True)
    existing.write_bytes(b"private test sentinel")
    second = opc.package(repo, out, author="李同学")
    assert second.name == "基于DeepTutor的AI家教-李同学.zip"
    assert first.read_bytes() == second.read_bytes()
    assert existing.read_bytes() == b"private test sentinel"
    assert opc.package(repo, out) == first
    assert not list(out.glob("opc-*"))
    assert first.stat().st_size <= 256_000_000
    with ZipFile(first) as archive:
        names = archive.namelist()
        assert opc.REPORT_NAME not in names
        assert b"offline book" in archive.read(opc.HANDBOOK)
        assert names == sorted(set(names))
        assert archive.testzip() is None
        assert all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in archive.infolist())
        assert not any(name.startswith(("DeepTutor/.git", "DeepTutor/.env")) for name in names)
        assert not any("DeepTutor/" + name in names for name in EXCLUDED)
        assert not any(b"private test sentinel" in archive.read(name) for name in names)
        assert "DeepTutor/deeptutor/learning/tests/test_other.py" not in names
        assert "DeepTutor/web/lib/data/profile.json" not in names
        for src, dest in opc.COVERS.items():
            assert archive.read(dest) == archive.read("DeepTutor/" + src)
        assert archive.read("DeepTutor/" + MODIFIED) == b"changed"
        assert archive.read("DeepTutor/" + UNCHANGED) == b"vendor license"
        assert archive.read("DeepTutor/web/components/learning/tutor/ModelPicker.tsx")
        assert archive.read("DeepTutor/web/tests/tutor-model-requests.spec.ts")
        assert archive.read("DeepTutor/web/public/provider-icons/llama-BRAND-USAGE.txt")
        assert archive.read("DeepTutor/web/public/provider-icons/llama-cpp.svg")
        assert archive.getinfo("DeepTutor/" + MODIFIED).comment.startswith(b"Modified")
        assert archive.getinfo("DeepTutor/" + ENTRY).comment.startswith(b"Added")
        assert not archive.getinfo("DeepTutor/" + UNCHANGED).comment
        assert archive.read(opc.SAMPLES + "2026（高二数学随堂小测）.pdf").startswith(b"%PDF-")
        assert archive.read(opc.SAMPLES + "2026（高中数学跨章节小测）.pdf").startswith(b"%PDF-")
        with Image.open(BytesIO(archive.read(opc.SAMPLES + "第一题示例解答.jpg"))) as sample:
            assert sample.format == "JPEG" and sample.size == (1100, 495)
            assert not sample.getexif()
        assert archive.read(opc.SAMPLES + "第一题待订正.jpg") != archive.read(
            opc.SAMPLES + "第一题示例解答.jpg"
        )
        note = archive.read("来源与修改说明.md").decode()
        assert "HKUDS/DeepTutor" in note and "修改" in note and "新增" in note
        assert MODIFIED in note and ENTRY in note and UNCHANGED not in note
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["commit"] == commit and manifest["upstream_commit"] == opc.UPSTREAM
        assert manifest["sha256"] == {
            path: sha256(archive.read(path)).hexdigest()
            for path in names
            if path != "manifest.json"
        }


def test_only_exact_reviewed_png_can_be_attached_and_covered_by_manifest(
    repo, tmp_path, monkeypatch
):
    add_covers(repo)
    report = tmp_path / "原始导出.png"
    Image.new("RGB", (2, 2), "white").save(report)
    original = report.read_bytes()
    digest = sha256(original).hexdigest()
    with pytest.raises(opc.PackageError, match="原图不同"):
        opc.package(repo, tmp_path, raccoon_report=report, check=True)
    monkeypatch.setattr(opc, "REPORT_SHA256", digest)
    args = ["--output-dir", str(tmp_path), "--raccoon-report", str(report)]
    assert opc.main([*args, "--check"]) == 0
    assert not list(tmp_path.glob("*.zip"))
    assert opc.main(args) == 0
    with ZipFile(tmp_path / opc._name("")) as archive:
        assert archive.read(opc.REPORT_NAME) == original
        assert json.loads(archive.read("manifest.json"))["sha256"][opc.REPORT_NAME] == digest
    report.write_bytes(original + b"unreviewed metadata")
    assert opc.main(args) == 1


def test_missing_report_or_non_png_is_rejected(tmp_path):
    with pytest.raises(opc.PackageError, match="PNG"):
        opc._reviewed_report(tmp_path / "not-present.png")
    other = tmp_path / "not-a-report.txt"
    other.write_bytes(b"file")
    with pytest.raises(opc.PackageError, match="PNG"):
        opc._reviewed_report(other)


def test_check_reports_missing_materials_but_writes_no_zip(repo, tmp_path, capsys):
    directory = tmp_path / "输出中文"
    args = ["--output-dir", str(directory)]
    assert opc.main([*args, "--check"]) == 0
    assert ENTRY in capsys.readouterr().out
    assert opc.main(args) == 1
    assert ENTRY in capsys.readouterr().err
    assert not directory.exists()
    assert not list(tmp_path.rglob("*.zip"))
    assert not list(tmp_path.rglob("opc-*"))


def test_no_in_repo_export_or_overwrite_of_existing_different_file(repo, tmp_path):
    add_covers(repo)
    with pytest.raises(opc.PackageError, match="仓库之外"):
        opc.package(repo, repo / "outside" / ".." / "test")
    existing = tmp_path / "基于DeepTutor的AI家教.zip"
    existing.write_bytes(b"previous submission")
    with pytest.raises(opc.PackageError, match="同名文件"):
        opc.package(repo, tmp_path)
    assert existing.read_bytes() == b"previous submission"
    assert not list(tmp_path.glob("opc-*"))


@pytest.mark.parametrize("author", ["../张", r"..\李", "a:b", "\n", "abc\u202e", " ", "姓" * 61])
def test_invalid_author_cannot_create_another_filename(author):
    with pytest.raises(opc.PackageError, match="姓名"):
        opc._name(author)


@pytest.mark.parametrize("path", ["../note", "a/../b", "a//b", "x\\y", "c:/src", "x/NUL.md", "x. "])
def test_windows_unsafe_archive_names_are_rejected(path):
    with pytest.raises(opc.PackageError, match="路径"):
        opc._safe_path(path)


def test_untrusted_generator_never_executes(repo, tmp_path):
    add_covers(repo)
    snapshot(repo, {opc.GENERATOR: b"raise AssertionError()"})
    with pytest.raises(opc.PackageError, match="脚本与已审核版本不同"):
        opc.package(repo, tmp_path)
    assert not list(tmp_path.glob("*.zip"))


def test_license_edits_and_missing_runtime_files_are_rejected(repo, tmp_path):
    add_covers(repo)
    snapshot(repo, {"LICENSE": b"custom terms"})
    with pytest.raises(opc.PackageError, match="许可证"):
        opc.package(repo, tmp_path)
    (repo / "web/app/layout.tsx").unlink()
    snapshot(repo, {"LICENSE": b"approved"})
    with pytest.raises(opc.PackageError, match="layout.tsx"):
        opc.package(repo, tmp_path)
    assert not list(tmp_path.glob("*.zip"))


def test_missing_new_component_is_reported_and_blocks_publication(repo, tmp_path, capsys):
    component = "web/components/learning/tutor/ModelPicker.tsx"
    (repo / component).unlink()
    add_covers(repo)
    opc.package(repo, tmp_path, check=True)
    assert component in capsys.readouterr().out
    with pytest.raises(opc.PackageError, match="ModelPicker.tsx"):
        opc.package(repo, tmp_path)
    assert not list(tmp_path.glob("*.zip"))


def test_approved_paths_must_be_regular_files(repo, tmp_path):
    add_covers(repo)
    oid = git(repo, "rev-parse", "HEAD:" + ENTRY)
    git(repo, "update-index", "--cacheinfo", f"120000,{oid},{ENTRY}")
    git(repo, "commit", "--no-gpg-sign", "-qm", "Synthetic symlink")
    with pytest.raises(opc.PackageError, match="链接文件"):
        opc.package(repo, tmp_path)
    assert not list(tmp_path.glob("*.zip"))


def test_sensitive_content_and_large_files_in_an_approved_path_stop_the_build(repo, tmp_path):
    add_covers(repo)
    fake = b"sk-" + b"X" * 44
    snapshot(repo, {ENTRY: fake})
    with pytest.raises(opc.PackageError, match="敏感") as info:
        opc.package(repo, tmp_path)
    assert fake.decode() not in str(info.value)
    snapshot(repo, {ENTRY: b"ok", MODIFIED: b'client_secret =\n"' + b"X" * 44 + b'"'})
    with pytest.raises(opc.PackageError, match="敏感"):
        opc.package(repo, tmp_path)
    snapshot(repo, {ENTRY: b"A" * (opc.FILE_LIMIT + 1), MODIFIED: b"changed"})
    with pytest.raises(opc.PackageError, match="超过"):
        opc.package(repo, tmp_path)
    assert not list(tmp_path.glob("*.zip"))


def test_zip_limit_is_enforced_after_compression_and_before_publication(tmp_path, monkeypatch):
    monkeypatch.setattr(opc, "LIMIT", 50)
    with pytest.raises(opc.PackageError, match="压缩包超过"):
        opc._archive(tmp_path / "check.zip", "reference", {"sample": b"abc"}, {}, {})


def test_real_course_viewer_is_generated_from_isolated_reviewed_inputs(tmp_path, monkeypatch):
    from scripts import build_math_tutor_handbook as handbook

    files = {
        name: (opc.ROOT / name).read_bytes().replace(b"\r\n", b"\n") for name in opc.HANDBOOK_FILES
    }
    assert opc._digest(files) == opc.HANDBOOK_SHA256
    altered = files | {opc.HANDBOOK_GENERATOR: b"raise AssertionError('untrusted')"}
    with pytest.raises(opc.PackageError, match="手册生成器"):
        opc._handbook(opc.ROOT, altered, tmp_path)
    assert not list(tmp_path.iterdir())
    if not (opc.ROOT / "web/node_modules/katex/dist/katex.min.js").is_file():
        pytest.skip("install web dependencies to run the isolated offline viewer smoke test")
    pages = opc._handbook(opc.ROOT, files, tmp_path)
    page = pages[opc.HANDBOOK]
    assert page == handbook.build_handbook()
    assert pages["打开体验.html"] == handbook.build_experience()
    assert b'id="offline-course"' in pages["打开体验.html"]
    assert "向量数量积".encode() in pages["打开体验.html"]
    assert b"data:font/woff2" in page and "二次错位相减".encode() in page
    assert set(opc.HANDBOOK_FILES) <= opc.TUTOR
    monkeypatch.setattr(opc, "KATEX_SHA256", "unreviewed")
    with pytest.raises(opc.PackageError, match="KaTeX"):
        opc._handbook(opc.ROOT, files, tmp_path)


def test_submission_text_and_review_routes_are_current():
    root = opc.ROOT
    text = (
        (root / "docs-for-dev/math-tutor-description.zh-CN.txt").read_text(encoding="utf-8").strip()
    )
    assert 350 <= len(text) <= 500 and len(text.split("\n\n")) == 3
    for key in ["基于DeepTutor的AI家教", "用户自行配置大模型API", "550", "199", "小浣熊", "7:12"]:
        assert key in text
    readme = (root / "docs-for-dev/math-tutor-submission.zh-CN.md").read_text(encoding="utf-8")
    for item in [
        "高中数学复习手册.html",
        "课程依据与参考书目.md",
        "第一题待订正.jpg",
        "配置大模型 API",
        "6",
        "39",
        "52",
        "独立",
    ]:
        assert item in readme
