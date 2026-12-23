"""Workspace-scoped access to the existing Chinese high-school mathematics database."""

from __future__ import annotations

from base64 import b64encode
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile

from deeptutor.multi_user.context import get_current_user
from deeptutor.runtime.home import get_runtime_home
from deeptutor.services.path_service import get_path_service
from deeptutor.services.workspace.context import current_workspace_id

from .exam_pdf import split_paper
from .exam_schema import CURRICULUM, SCHEMA
from .exam_sources import EXAM_SNAPSHOTS
from .exam_topics import classify
from .tutor_coach import _FULL_WIDTH, _number

DB_NAME = "高考数学题库.sqlite3"
MAX_PDF_BYTES = 20 * 1024 * 1024


def bank_path() -> Path:
    if get_current_user().is_admin and not current_workspace_id():
        configured = os.environ.get("DEEPTUTOR_MATH_BANK")
        if configured:
            return Path(configured).expanduser().resolve()
        local = get_runtime_home().parent / "教材资源" / DB_NAME
        if local.is_file():
            return local
    return get_path_service().get_question_dir() / DB_NAME


def _seed(conn):
    for book, number, chapter, names in CURRICULUM:
        conn.execute(
            "INSERT OR IGNORE INTO chapters(volume,chapter_no,title) VALUES(?,?,?)",
            (book, number, chapter),
        )
        chapter_id = conn.execute(
            "SELECT id FROM chapters WHERE volume=? AND chapter_no=?", (book, number)
        ).fetchone()[0]
        conn.executemany(
            "INSERT OR IGNORE INTO knowledge_points(chapter_id,name) VALUES(?,?)",
            [(chapter_id, name) for name in names.split()],
        )


@contextmanager
def _open(path, *, write=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        if write or not conn.execute("SELECT 1 FROM sqlite_master WHERE name='papers'").fetchone():
            conn.execute("BEGIN IMMEDIATE")
            if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='papers'").fetchone():
                # executescript would commit before creating the tables.
                for statement in SCHEMA.split(";"):
                    if statement.strip():
                        conn.execute(statement)
                _seed(conn)
        yield conn
        conn.commit()
    finally:
        conn.close()


def catalog(path: Path) -> dict:
    with _open(path) as conn:
        papers = conn.execute("""
            SELECT p.id,p.year,p.name,p.sha256,count(q.id) AS total
            FROM papers p JOIN questions q ON p.id=q.paper_id
            GROUP BY p.id ORDER BY p.year DESC,p.id DESC
        """)
        topics = dict.fromkeys(
            r[0] for r in conn.execute("SELECT name FROM knowledge_points ORDER BY chapter_id,id")
        )
        for *_, names in CURRICULUM:
            topics.update(dict.fromkeys(names.split()))
        result = []
        for row in papers:
            item = dict(row)
            item["gaokao"] = item.pop("sha256") in EXAM_SNAPSHOTS
            result.append(item)
        return {"papers": result, "topics": list(topics)}


def paper_questions(path: Path, paper_id: int) -> list[dict]:
    with _open(path) as conn:
        rows = conn.execute(
            """
            SELECT q.id,q.number,q.title,q.kind,k.name
            FROM questions q JOIN question_knowledge r ON r.question_id=q.id
            JOIN knowledge_points k ON k.id=r.knowledge_id
            WHERE q.paper_id=? ORDER BY q.number,r.is_primary DESC,k.id
        """,
            (paper_id,),
        )
        questions = {}
        for row in rows:
            item = questions.setdefault(
                row["id"],
                dict(
                    id=row["id"],
                    number=row["number"],
                    kind=row["kind"],
                    title=row["title"],
                    tags=[],
                ),
            )
            item["tags"].append(row["name"])
        return list(questions.values())


def question_image(path: Path, question_id: int) -> bytes | None:
    with _open(path) as conn:
        row = conn.execute(
            "SELECT png FROM question_images WHERE question_id=?", (question_id,)
        ).fetchone()
        return row[0] if row else None


def _title(text):
    stem = re.sub(
        r"^\s*(?:[(（]\d+[)）]|\d+[.．、]?)\s*(?:[（(](?:本小题)?\d+\s*分[）)])?", "", text
    )
    return " ".join(re.split(r"\(A\)|（A）|A[.．]", stem, 1)[0].split())[:90]


def preview_paper(path: Path, data: bytes) -> dict:
    with _open(path) as conn:
        found = conn.execute(
            "SELECT id FROM papers WHERE sha256=?", (sha256(data).hexdigest(),)
        ).fetchone()
        if found:
            return {"existing": found[0], "questions": []}
    return {
        "existing": None,
        "questions": [
            {
                "number": q.number,
                "kind": q.kind,
                "title": _title(q.text),
                "tags": classify(q.text),
                "image": b64encode(q.png).decode("ascii"),
            }
            for q in split_paper(data)
        ],
    }


def personal_answer(kind: str, value: str) -> str | None:
    """Normalize a key the local grader can judge. Blank skips a question, None is invalid."""
    if not isinstance(value, str) or len(value) > 100:
        return None
    value = value.strip().translate(_FULL_WIDTH).upper()
    if not value:
        return ""
    if kind == "单选题" and re.fullmatch("[A-D]", value):
        return value
    if kind == "多选题" and re.fullmatch("[A-D]{2,4}", value) and len(set(value)) == len(value):
        return "".join(sorted(value))
    if kind == "填空题" and len(value.splitlines()) == 1 and _number(value) is not None:
        return re.sub(r"\s", "", value)
    return None


def save_paper(
    path: Path,
    data: bytes,
    year: int,
    name: str,
    tags: list[list[str]],
    keys: list[str] | None = None,
) -> dict:
    name = name.strip()
    if not name or len(name) > 100:
        raise ValueError("请填写 1 至 100 个字符的试卷名称。")
    digest = sha256(data).hexdigest()
    questions = split_paper(data)
    if len(tags) != len(questions):
        raise ValueError("题量已变化，请重新预览试卷。")
    if keys is None:
        keys = [""] * len(questions)
    if not isinstance(keys, list) or len(keys) != len(questions):
        raise ValueError("参考答案数量与题量不一致，未填写的题目请留空。")
    answers = []
    for question, value in zip(questions, keys, strict=True):
        answer = personal_answer(question.kind, value)
        if answer is None:
            raise ValueError(
                f"第 {question.number} 题的参考答案格式错误。"
                "单选请填 A 至 D，多选请填不重复的字母组合（如 AC），"
                "填空请填数字或分数，解答题请留空。"
            )
        answers.append(answer)
    relative = Path("导入试卷") / f"{digest}.pdf"
    target = path.parent / relative
    created = False
    try:
        with _open(path, write=True) as conn:
            # Serialize duplicate checks, paper and topic inserts under the same lock.
            existing = conn.execute("SELECT id FROM papers WHERE sha256=?", (digest,)).fetchone()
            if existing:
                return {"id": existing[0], "created": 0}
            if conn.execute(
                "SELECT 1 FROM papers WHERE year=? AND name=?", (year, name)
            ).fetchone():
                raise ValueError("同年已有同名试卷，请核对年份或修改卷名。")
            if any(answers):
                # Keep the original bank schema intact until a new paper includes a key.
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS personal_answer_keys (
                        question_id INTEGER PRIMARY KEY REFERENCES questions(id) ON DELETE CASCADE,
                        answer TEXT NOT NULL CHECK(length(answer) BETWEEN 1 AND 100)
                    )
                """)
            _seed(conn)
            ids = {r["name"]: r["id"] for r in conn.execute("SELECT id,name FROM knowledge_points")}
            paper_id = conn.execute(
                "INSERT INTO papers(year,name,pdf_path,sha256) VALUES(?,?,?,?)",
                (year, name, relative.as_posix(), digest),
            ).lastrowid
            for q, names, answer in zip(questions, tags, answers, strict=True):
                if not names or len(set(names)) != len(names) or not set(names) <= ids.keys():
                    raise ValueError(f"第 {q.number} 题的知识点为空、重复或无效。")
                qid = conn.execute(
                    "INSERT INTO questions(paper_id,number,kind,title,search_text) VALUES(?,?,?,?,?)",
                    (paper_id, q.number, q.kind, _title(q.text), q.text),
                ).lastrowid
                if answer:
                    conn.execute(
                        "INSERT INTO personal_answer_keys(question_id,answer) VALUES(?,?)",
                        (qid, answer),
                    )
                conn.execute("INSERT INTO question_images VALUES(?,?)", (qid, q.png))
                conn.executemany(
                    "INSERT INTO source_regions VALUES(?,?,?,?,?,?,?)",
                    [(qid, i, *region) for i, region in enumerate(q.regions, 1)],
                )
                conn.executemany(
                    "INSERT INTO question_knowledge VALUES(?,?,?)",
                    [(qid, ids[topic], int(i == 0)) for i, topic in enumerate(names)],
                )
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                with NamedTemporaryFile(dir=target.parent, delete=False) as temp:
                    temp_path = Path(temp.name)
                try:
                    temp_path.write_bytes(data)
                    temp_path.replace(target)
                    created = True
                finally:
                    temp_path.unlink(missing_ok=True)
            elif sha256(target.read_bytes()).hexdigest() != digest:
                raise ValueError("原卷文件校验失败，请检查导入试卷目录。")
            return {"id": paper_id, "created": len(questions)}
    except Exception:
        if created:
            target.unlink(missing_ok=True)
        raise
