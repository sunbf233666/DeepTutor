"""Build a local competition ZIP from a pinned Git snapshot, never a worktree copy.

    python scripts/package_math_tutor_opc.py --check
    python scripts/package_math_tutor_opc.py --output-dir ../参赛材料 [--author 姓名] [--raccoon-report 报告.png]

Use a full clone, the project's Python environment and the locked web dependencies.
An optional reviewed PNG export can be included as evidence of the lesson design.
The same inputs, dependencies, system fonts and Python produce the same ZIP.
No account information or remote configuration is used or included.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import NamedTuple
import unicodedata
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "37d9d984683e014a17c01751baf391dbe2933eec"
LIMIT = 256_000_000
FILE_LIMIT = 2_000_000
GENERATOR = "scripts/prepare_math_tutor_demo.py"
# Only run this reviewed version of the deterministic, sample-only generator.
GENERATOR_SHA256 = "55cafa9597a25370160f5c57fa82f7881e11e6a35787fa3f7552135ca417dcca"
SAMPLES = "教材资源/家教演示样卷/"
HANDBOOK = "高中数学复习手册.html"
HANDBOOK_GENERATOR = "scripts/build_math_tutor_handbook.py"
HANDBOOK_TEMPLATE = "scripts/resources/math_tutor_handbook.zh-CN.html"
# Build the local-only lesson viewer in isolation, without importing the worktree.
HANDBOOK_FILES = {
    HANDBOOK_GENERATOR,
    HANDBOOK_TEMPLATE,
    "scripts/resources/math_tutor_errors.zh-CN.json",
    "examples/math-tutor-opc/index.html",
    *(
        "deeptutor/services/practice/" + module + ".py"
        for module in """exam_schema tutor_coach tutor_guide_types tutor_guides
        tutor_guides_conics tutor_guides_sequences tutor_guides_advanced tutor_guides_core
        tutor_guides_required_one tutor_guides_required_two tutor_guides_elective
        tutor_challenges tutor_challenge_functions tutor_challenge_vectors tutor_challenge_elective
        tutor_method_drills tutor_drills tutor_mandatory_drills tutor_review_drills tutor_lessons
        tutor_workings_core tutor_workings_advanced tutor_workings_reviewed
        tutor_repairs_core tutor_repairs_advanced tutor_repairs_focus""".split()
    ),
}
HANDBOOK_SHA256 = "f6bd1fe5baca71ad6cf6999aa1f1934b1410f002f62f3a1cf723c9e59e7c5db0"
KATEX_SHA256 = "3d6c2bc1889f3ce4791fec1ff49667fa9239eece3c4f8ff99e557e28713531b6"

REPORT_NAME = "小浣熊创作记录/公交时刻表里的等差数列.png"
REPORT_SHA256 = "186b25de8cc8bc5598a7b5e19eb338c03dc2ff9807bc867352aa57e674c02c5a"
COVERS = {
    "docs-for-dev/math-tutor-creation.zh-CN.md": "小浣熊创作过程.md",
    "docs-for-dev/math-tutor-references.zh-CN.md": "课程依据与参考书目.md",
    "scripts/resources/math_tutor_demo.zh-CN.html": "比赛演示卡.html",
    "examples/math-tutor-opc/index.html": "打开体验.html",
    "docs-for-dev/math-tutor-submission.zh-CN.md": "请先阅读.md",
    "docs-for-dev/math-tutor-description.zh-CN.txt": "作品介绍.txt",
}

# Even these trees only admit regular files present in the *upstream* commit.
# New files must be explicitly listed below. No settings/data or repo history.
RUNTIME = (
    "deeptutor/",
    "deeptutor_cli/",
    "deeptutor_web/",
    "requirements/",
    "packaging/deeptutor-cli/",
    "packages/chat-engine/src/",
    "web/app/",
    "web/components/",
    "web/context/",
    "web/contracts/",
    "web/eslint/",
    "web/features/",
    "web/hooks/",
    "web/i18n/",
    "web/lib/",
    "web/locales/",
    "web/public/",
    "web/scripts/",
    "web/shared/",
    "web/types/",
    "web/vendor/",
)
BUILD = set(
    """LICENSE README.md THIRD_PARTY_NOTICES.md CITATION.cff CONTRIBUTORS.md
    MANIFEST.in pyproject.toml setup.py build_metadata.py build_support.py requirements.txt
    scripts/build_modules.py scripts/build_router_index.py scripts/check_minimal_install.py
    scripts/check_module_install.py scripts/export_frontend_contracts.py scripts/install_extras.py
    scripts/sync_module_requirements.py scripts/prepare_web_package.py scripts/pb_setup.py
    packages/chat-engine/package.json packages/chat-engine/package-lock.json
    packages/chat-engine/tsconfig.json web/.dependency-cruiser.cjs web/.prettierrc.json
    web/eslint.config.mjs web/next-env.d.ts web/next.config.js web/package-lock.json
    web/package.json web/postcss.config.js web/proxy.ts web/tailwind.config.js
    web/tsconfig.json web/tsconfig.node-tests.json web/vitest.config.mts
    tests/__init__.py tests/conftest.py tests/api/__init__.py tests/scripts/__init__.py
    tests/services/__init__.py web/tests/setup/rendered.ts docs-for-dev/PRACTICE.md
    assets/figs/logo/README.md""".split()
)
BUILD.update(
    f"assets/figs/logo/{color}-{kind}.png"
    for color in ("black", "color")
    for kind in ("logo", "word", "full")
)
TUTOR = {
    *COVERS,
    GENERATOR,
    *HANDBOOK_FILES,
    "scripts/package_math_tutor_opc.py",
    "scripts/start_math_tutor.py",
    "start_math_tutor.cmd",
    "docs-for-dev/math-tutor-demo.zh-CN.md",
    "deeptutor/api/routers/math_tutor.py",
    "deeptutor/services/model_selection/launcher.py",
    "web/app/(workspace)/learning/tutor/page.tsx",
    "web/components/learning/practice/MathPapers.tsx",
    "web/tests/tutor-model-requests.spec.ts",
    "web/tests/math-tutor-opc.test.mjs",
    "web/tests/math-tutor-handbook.test.mjs",
    "tests/api/test_math_papers.py",
    "tests/services/model_selection/test_launcher.py",
    "tests/unit/test_math_tutor.py",
    "tests/scripts/test_package_math_tutor_opc.py",
    "tests/scripts/test_prepare_math_tutor_demo.py",
    "tests/scripts/test_start_math_tutor.py",
}
TUTOR.update(
    "deeptutor/services/practice/" + name + ".py"
    for name in """exam_bank exam_pdf exam_schema exam_sources exam_topics
    tutor_bank tutor_coach tutor_dialogue tutor_drills tutor_image tutor_lessons
    tutor_corrections tutor_repairs tutor_repairs_advanced tutor_repairs_core tutor_repairs_focus
    tutor_repairs_reviewed tutor_step_evidence tutor_uploaded_repairs tutor_evidence_core tutor_evidence_advanced
    tutor_mandatory_drills tutor_plan tutor_readings tutor_record tutor_registration
    tutor_review_drills tutor_runtime tutor_store tutor_topics tutor_vault tutor_vault_pages""".split()
)
TUTOR.update(
    "web/components/learning/tutor/" + name
    for name in """Collection.module.css Collection.tsx Conversation.tsx Mistakes.module.css
    CorrectionPanel.module.css CorrectionPanel.tsx MathText.tsx WorkedMethods.module.css WorkedMethods.tsx
    Mistakes.tsx ModelPicker.tsx PracticePanel.module.css PracticePanel.tsx StartCourse.tsx StudyPanels.tsx
    StudyTools.tsx TopicLab.tsx TopicLabCurves.tsx TopicLabFunctions.tsx TopicLabGeometry.tsx
    TopicLabInvestigations.tsx TopicLabLogic.tsx TopicLabNumbers.tsx TopicLabPlots.tsx
    TopicLabSampling.tsx TopicLabSpace.tsx Tutor.module.css TutorPage.tsx course.ts requests.ts
    types.ts useTutorDrafts.ts""".split()
)
TUTOR.update(
    "tests/unit/test_tutor_" + name + ".py"
    for name in """bank coach conflicts corrections dialogue drills guides lessons mandatory_drills readings
    challenge_functions challenge_vectors challenge_elective
    registration review_drills runtime vault guides_required_one guides_required_two guides_elective
    evidence_advanced evidence_core workings_core workings_advanced workings_reviewed uploaded_repairs""".split()
)
TUTOR.update(
    "web/tests/" + name + ".spec.tsx"
    for name in """math-papers math-tutor topic-lab topic-lab-logic topic-lab-space
    tutor-collection tutor-methods tutor-mistakes tutor-practice""".split()
)
NOTICES = {
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "CITATION.cff",
    "web/app/fonts/OFL.txt",
    "web/public/provider-icons/LICENSE.llama-brand",
    "web/public/provider-icons/LICENSE.lobehub",
    "web/public/provider-icons/llama-BRAND-USAGE.txt",
    "web/public/provider-icons/sources.json",
    "web/shared/ui/number-field/LICENSE",
    "web/vendor/thinking-orbs/LICENSE",
}
REQUIRED = {
    *NOTICES,
    "pyproject.toml",
    "requirements/full.txt",
    "web/package.json",
    "web/package-lock.json",
    "web/app/fonts/hangul-sans-variable.woff2",
    "web/app/(workspace)/learning/tutor/page.tsx",
    "deeptutor/api/routers/math_tutor.py",
    "scripts/start_math_tutor.py",
    "start_math_tutor.cmd",
    GENERATOR,
}


class PackageError(Exception):
    """An actionable packaging error without raw source or command output."""


class Entry(NamedTuple):
    mode: str
    oid: str
    size: int


def _git(root: Path, *args: str, data: bytes | None = None) -> bytes:
    result = subprocess.run(
        ["git", "--no-replace-objects", *args],
        cwd=root,
        input=data,
        capture_output=True,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"},
    )
    if result.returncode:
        raise PackageError("无法读取已提交的源码和上游基线。请使用包含完整历史的 Git 仓库。")
    return result.stdout


def _tree(root: Path, revision: str) -> dict[str, Entry]:
    tree = {}
    for row in _git(root, "ls-tree", "-rlz", "--full-tree", revision).split(b"\0"):
        if row:
            meta, path = row.split(b"\t", 1)
            mode, kind, oid, size = meta.decode("ascii").split()
            if kind == "blob":
                tree[path.decode("utf-8")] = Entry(mode, oid, int(size))
    return tree


def _allowed_upstream(path: str) -> bool:
    if path in BUILD:
        return True
    if not path.startswith(RUNTIME) or "/tests/" in path:
        return False
    if any(
        part.startswith(".") or part in {"data", "node_modules", "fixtures"}
        for part in path.split("/")
    ):
        return False
    if path.startswith("web/public/"):
        # Only upstream service icons, attribution files and application branding.
        return path.startswith(
            (
                "web/public/brand/",
                "web/public/provider-icons/",
                "web/public/knowledge-engine-icons/",
                "web/public/agent-icons/",
                "web/public/partners/",
            )
        ) or path.removeprefix("web/public/") in {
            "apple-touch-icon.png",
            "favicon-16x16.png",
            "favicon-32x32.png",
            "logo.png",
            "logo-ver2.png",
            "logo_black.png",
            "banner.png",
        }
    return (
        path.endswith(
            tuple(".py .js .mjs .cjs .ts .tsx .mts .css .yaml .json .md .toml /LICENSE".split())
        )
        or (path.startswith("requirements/") and path.endswith(".txt"))
        or path
        in {
            "web/app/fonts/hangul-sans-variable.woff2",
            "web/app/fonts/OFL.txt",
        }
    )


def _safe_path(name: str) -> None:
    for part in name.split("/"):
        if (
            not part
            or part.endswith((" ", "."))
            or not part.isprintable()
            or re.search(r'[\\:*?"<>|]', part)
            or re.fullmatch(r"CON|NUL|PRN|AUX|COM[0-9]|LPT[0-9]", part.split(".")[0], re.I)
        ):
            raise PackageError("压缩包内包含无法在 Windows 安全解压的路径。")


def _name(author: str) -> str:
    author = unicodedata.normalize("NFC", author)
    if author and (
        len(author) > 60
        or not re.fullmatch(r"[\w· -]+", author)
        or author.strip() != author
        or not any(ch.isalnum() for ch in author)
    ):
        raise PackageError("姓名只能包含文字、数字、间隔号、空格、连字符和下划线，最多 60 字。")
    return "基于DeepTutor的AI家教" + ("-" + author if author else "") + ".zip"


def _blobs(root: Path, selected: dict[str, Entry]) -> dict[str, bytes]:
    # Request the exact object IDs from the snapshot in one Git process. A checkout,
    # filter, uncommitted edit or concurrent branch switch cannot change these bytes.
    if sum(row.size for row in selected.values()) > LIMIT:
        raise PackageError("源码体积异常，请检查打包白名单。")
    query = "".join(row.oid + "\n" for row in selected.values()).encode("ascii")
    stream = BytesIO(_git(root, "cat-file", "--batch", data=query))
    files = {}
    for path, row in selected.items():
        if stream.readline() != f"{row.oid} blob {row.size}\n".encode("ascii"):
            raise PackageError("读取源码对象失败，请检查本地仓库。")
        files[path] = stream.read(row.size)
        if stream.read(1) != b"\n":
            raise PackageError("源码对象不完整。")
    return files


def _samples(generator: bytes, folder: Path) -> dict[str, bytes]:
    if sha256(generator).hexdigest() != GENERATOR_SHA256:
        raise PackageError("样卷生成脚本与已审核版本不同，请核对后更新脚本校验值。")
    # Use only the committed script, not an import from the current checkout.
    # The in-memory generators never read a student or an existing local packet.
    (folder / "generator.py").write_bytes(generator)
    driver = (
        "import runpy; from pathlib import Path\n"
        "g = runpy.run_path('generator.py')\n"
        "Path('paper.pdf').write_bytes(g['make_paper']())\n"
        "Path('cross.pdf').write_bytes(g['make_cross_paper']())\n"
        "Path('solution.jpg').write_bytes(g['make_solution']())\n"
        "Path('mistake.jpg').write_bytes(g['make_solution'](mistaken=True))\n"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", driver], cwd=folder, capture_output=True
    )
    if result.returncode:
        raise PackageError("无法生成示例材料。请用安装了 Pillow 和 ReportLab 的项目 Python 环境。")
    paper = (folder / "paper.pdf").read_bytes()
    cross = (folder / "cross.pdf").read_bytes()
    photo = (folder / "solution.jpg").read_bytes()
    mistake = (folder / "mistake.jpg").read_bytes()
    if (
        not paper.startswith(b"%PDF-")
        or not cross.startswith(b"%PDF-")
        or paper == cross
        or photo == mistake
        or not all(image.startswith(b"\xff\xd8\xff") for image in (photo, mistake))
    ):
        raise PackageError("样卷或示例解答格式异常。")
    return {
        SAMPLES + "2026（高二数学随堂小测）.pdf": paper,
        SAMPLES + "2026（高中数学跨章节小测）.pdf": cross,
        SAMPLES + "第一题示例解答.jpg": photo,
        SAMPLES + "第一题待订正.jpg": mistake,
    }


def _digest(files: dict[str, bytes]) -> str:
    """Hash the reviewed relative names and exact file contents together."""
    state = sha256()
    for name, data in sorted(files.items()):
        state.update(name.encode("utf-8") + b"\0" + sha256(data).digest())
    return state.hexdigest()


def _katex_assets(root: Path) -> dict[str, bytes]:
    base = root / "web/node_modules/katex"
    names = ["LICENSE", "dist/katex.min.css", "dist/katex.min.js"]
    names += ["dist/fonts/" + font.name for font in (base / "dist/fonts").glob("KaTeX_*.woff2")]
    if len(names) != 23:
        raise PackageError(
            "复习手册需要本地 KaTeX。请运行 npm.cmd --prefix web ci --legacy-peer-deps。"
        )
    library = {}
    for name in names:
        source = base / name
        if source.is_symlink() or not source.is_file() or source.stat().st_size > FILE_LIMIT:
            raise PackageError("请核对本地 KaTeX 文件。")
        library["web/node_modules/katex/" + name] = source.read_bytes()
    if _digest(library) != KATEX_SHA256:
        raise PackageError("KaTeX 与项目锁定版本不同，请核对前端依赖。")
    return library


def _handbook(root: Path, files: dict[str, bytes], work: Path) -> dict[str, bytes]:
    inputs = {name: files[name] for name in HANDBOOK_FILES}
    if _digest(inputs) != HANDBOOK_SHA256:
        raise PackageError("手册生成器或课程与已审核版本不同，请复核源码后更新校验值。")
    snapshot = work / "handbook"
    inputs.update(_katex_assets(root))
    for package in ("deeptutor", "deeptutor/services", "deeptutor/services/practice"):
        inputs[package + "/__init__.py"] = b""
    for path, content in inputs.items():
        _safe_path(path)
        dest = snapshot / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-X",
            "utf8",
            HANDBOOK_GENERATOR,
            "--output",
            "book.html",
            "--demo-output",
            "practice.html",
        ],
        cwd=snapshot,
        capture_output=True,
    )
    if result.returncode:
        raise PackageError("手册生成失败，请用安装项目依赖的 Python 运行。")
    output = {
        HANDBOOK: (snapshot / "book.html").read_bytes(),
        "打开体验.html": (snapshot / "practice.html").read_bytes(),
    }
    for name, page in output.items():
        if (
            len(page) > FILE_LIMIT
            or not page.startswith(b"<!doctype html>")
            or b"data:font/woff2;base64," not in page
            or b"@@COURSE@@" in page
            or b"<!-- OFFLINE COURSE -->" in page
            or _PRIVATE.search(page)
        ):
            raise PackageError(f"{name} 未通过大小、离线资源或隐私检查。")
    return output


def _provenance(commit: str, changes: dict[str, str]) -> bytes:
    rows = [
        "# 来源与修改说明",
        "",
        "本作品基于 [HKUDS/DeepTutor](https://github.com/HKUDS/DeepTutor) 进行二次开发。"
        "上游原有功能及第三方素材归原作者所有。参赛者的改动集中在高中数学课程、互动演示、"
        "试卷分类与练习、作答反馈和 Obsidian 联动。列出上游来源不代表其对本作品的认可或背书。",
        "",
        f"- 上游基线 `{UPSTREAM}`",
        f"- 打包提交 `{commit}`",
        "- 许可证与引用见 DeepTutor/LICENSE、DeepTutor/THIRD_PARTY_NOTICES.md 和 DeepTutor/CITATION.cff。",
        "- 服务商图标用于标识对应产品。Llama.cpp 标志来自 [ggml-org/llama.brand]"
        "(https://github.com/ggml-org/llama.brand)，授权条款与来源见 DeepTutor/web/public/provider-icons/。",
        "- 根目录说明复制自本次提交。两份原创样卷及正误两张解答图由脚本生成。"
        "高中数学复习手册和练习页由本次提交的课程生成，均嵌入 KaTeX 0.16.27 的脚本、样式、字体和许可证。"
        "教材与教辅目录参见课程依据与参考书目.md。",
        "压缩包只选取运行、构建、验证和说明所需的部分文件，不包含项目历史。",
        "",
        "## 相对上游基线的文件变更",
        "",
        "下列路径以 DeepTutor 目录为起点。新增表示本分支添加，修改表示本分支改动了上游同名文件。"
        "未列出的随包源码文件沿用上游内容。",
        "",
        "| 变更 | 相对路径 |",
        "| --- | --- |",
        *(f"| {kind} | `{path}` |" for path, kind in sorted(changes.items())),
        "",
    ]
    return "\n".join(rows).encode("utf-8")


_PRIVATE = re.compile(
    rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|"
    rb"(?:sk-[a-zA-Z0-9_-]{24,}|gh[pousr]_[a-zA-Z0-9]{32,}|github_pat_[a-zA-Z0-9_]{40,})|"
    rb"(?:[A-Z]:[\\/]+Users[\\/]+|/Users/|/home/)[^\\/\s]+[\\/]+(?:\.codex|\.ssh|Desktop|Documents)[\\/]|"
    rb"""(?:api[_-]?key|access[_-]?token|client[_-]?secret)["']?\s*[:=]\s*["'][A-Za-z0-9_./+-]{24,}["']""",
    re.I,
)


def _sources(root: Path, commit: str, check: bool):
    base = _tree(root, UPSTREAM)
    tree = _tree(root, commit)
    baseline = {name for name in base if _allowed_upstream(name)}
    allowed = TUTOR | baseline
    missing = sorted(TUTOR - tree.keys())
    required = REQUIRED | (baseline if check else allowed)
    if absent := sorted(required - tree.keys()):
        raise PackageError("缺少已提交的必要文件，请先提交再打包\n" + "\n".join(absent))
    for path in sorted(NOTICES):
        if base.get(path) != tree[path]:
            raise PackageError("请保留上游许可证、引用和素材来源文件 " + path)
    selected = {}
    changes = {}
    windows_names = set()
    for path in sorted(allowed & tree.keys()):
        _safe_path(path)
        identity = unicodedata.normalize("NFC", path).casefold()
        if identity in windows_names:
            raise PackageError("存在 Windows 不区分大小写的重名路径。")
        windows_names.add(identity)
        row = tree[path]
        if row.mode not in {"100644", "100755"}:
            raise PackageError("不能打包链接文件 " + path)
        if row.size > FILE_LIMIT:
            raise PackageError("白名单内文件超过 2 MB，请复核 " + path)
        if base.get(path) != row:
            changes[path] = "修改" if path in base else "新增"
        selected[path] = row
    files = _blobs(root, selected)
    for path in changes:
        data = files[path]
        if b"\0" in data or data.startswith(b"version https://git-lfs.github.com/spec/"):
            raise PackageError("白名单内文件含二进制数据或 Git LFS 指针 " + path)
        if _PRIVATE.search(data):
            # Some upstream API schemas contain example home directory paths.
            # Grandfather exact original lines, never changed or newly added ones.
            if path in base and all(
                b"\n" not in hit[0] and b"\r" not in hit[0] for hit in _PRIVATE.finditer(data)
            ):
                previous = _blobs(root, {path: base[path]})[path]
                original = set(previous.splitlines())
                if all(line in original for line in data.splitlines() if _PRIVATE.search(line)):
                    continue
            raise PackageError("请先人工核对可能含敏感信息或非源码的文件 " + path)
    for path in COVERS.keys() & files.keys():
        if not files[path].decode("utf-8-sig").strip():
            raise PackageError("参赛材料为空 " + path)
    return files, selected, changes, missing


def _archive(
    target: Path,
    commit: str,
    files: dict[str, bytes],
    selected: dict[str, Entry],
    changes: dict[str, str],
) -> None:
    manifest = {
        "commit": commit,
        "upstream": "https://github.com/HKUDS/DeepTutor",
        "upstream_commit": UPSTREAM,
        "sha256": {name: sha256(payload).hexdigest() for name, payload in files.items()},
    }
    files["manifest.json"] = (
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode()
    with ZipFile(target, "x", compression=ZIP_DEFLATED) as archive:
        for name, contents in sorted(files.items()):
            _safe_path(name)
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            path = name.removeprefix("DeepTutor/")
            info.external_attr = (
                int(selected[path].mode, 8) if path in selected else 0o100644
            ) << 16
            if path in changes:
                info.comment = (
                    b"Modified from HKUDS/DeepTutor for AI math tutor"
                    if changes[path] == "修改"
                    else b"Added for AI math tutor"
                )
            archive.writestr(info, contents, compress_type=ZIP_DEFLATED, compresslevel=9)
    if target.stat().st_size > LIMIT:
        raise PackageError(f"压缩包超过 {LIMIT:,} 字节上限。")
    with ZipFile(target) as archive:
        if archive.namelist() != sorted(files) or any(
            archive.read(name) != data for name, data in files.items()
        ):
            raise PackageError("压缩包回读校验失败。")


def _reviewed_report(path: Path) -> bytes:
    """Accept only the exact original export, including its AIGC attribution."""
    if path.is_symlink() or not path.is_file() or path.suffix.lower() != ".png":
        raise PackageError("创作记录必须是已审核的 PNG 原图，不能使用链接文件。")
    with path.open("rb") as stream:
        data = stream.read(FILE_LIMIT + 1)
    if len(data) > FILE_LIMIT or sha256(data).hexdigest() != REPORT_SHA256:
        raise PackageError("创作记录与已审核的 PNG 原图不同，请勿使用个人截图或其他文件。")
    return data


def package(
    root: Path,
    output_dir: Path,
    *,
    author: str = "",
    check: bool = False,
    raccoon_report: Path | None = None,
) -> Path | None:
    root = root.resolve(strict=True)
    output_dir = output_dir.resolve()
    name = _name(author)
    if output_dir.is_relative_to(root):
        raise PackageError("请将输出目录设在源码仓库之外。")
    report = _reviewed_report(raccoon_report) if raccoon_report is not None else None
    commit = _git(root, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    files, selected, changes, missing = _sources(root, commit, check)
    if not check:
        output_dir.mkdir(parents=True, exist_ok=True)
    parent = output_dir if not check or output_dir.is_dir() else root.parent
    with TemporaryDirectory(prefix="opc-", dir=parent) as tmp:
        work = Path(tmp)
        payload = {"DeepTutor/" + key: value for key, value in files.items()}
        payload.update({dest: files[src] for src, dest in COVERS.items() if src in files})
        payload.update(_samples(files[GENERATOR], work))
        if HANDBOOK_FILES <= files.keys():
            payload.update(_handbook(root, files, work))
        if report is not None:
            payload[REPORT_NAME] = report
        payload["来源与修改说明.md"] = _provenance(commit, changes)
        archive = work / name
        _archive(archive, commit, payload, selected, changes)
        size = archive.stat().st_size
        digest = sha256(archive.read_bytes()).hexdigest()
        if missing:
            print("仅完成部分源码和样卷校验，以下文件尚未提交\n" + "\n".join(missing))
        print(f"提交 {commit}\n文件 {len(payload)} 个，压缩后 {size:,} 字节\nSHA-256 {digest}")
        if check:
            return None
        destination = output_dir / name
        try:
            # Atomic, no replacement. Both paths share the output filesystem.
            os.link(archive, destination)
        except FileExistsError:
            if (
                destination.is_symlink()
                or not destination.is_file()
                or destination.stat().st_size != size
                or sha256(destination.read_bytes()).hexdigest() != digest
            ):
                raise PackageError("输出目录已有不同内容的同名文件，请选择其他目录。") from None
        print(f"已核验 {destination}")
        return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="将已提交的数学家教源码和原创样卷打包到仓库外。")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT.parent / "参赛材料",
        help="输出目录，默认在仓库旁的参赛材料中。",
    )
    parser.add_argument("--author", default="", help="可选，仅用于文件名。")
    parser.add_argument(
        "--raccoon-report", type=Path, help="可选，附上经过校验的商汤小浣熊报告 PNG 原图。"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="试打包并回读校验，不保留 ZIP。部分文件尚未提交时列出缺件。",
    )
    args = parser.parse_args(argv)
    try:
        package(
            ROOT,
            args.output_dir,
            author=args.author,
            check=args.check,
            raccoon_report=args.raccoon_report,
        )
    except (PackageError, OSError, UnicodeError) as exc:
        print(f"打包失败　{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
