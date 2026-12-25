"""Workspace-private study records. The paper bank remains independent."""

from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import stat

from . import tutor_registration
from .tutor_coach import update_mastery


class StaleEdit(ValueError):
    """The student has edited the same item in another tab or in Obsidian."""


def _storage() -> Path:
    folder = tutor_registration.vault_root().parent
    file = folder / "student.sqlite3"
    for path in (folder.parent, folder, file):
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if (
            stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or (path == file and (info.st_nlink != 1 or not stat.S_ISREG(info.st_mode)))
            or (path != file and not stat.S_ISDIR(info.st_mode))
        ):
            raise ValueError("学习记录路径异常，请检查当前工作区。")
    folder.mkdir(parents=True, exist_ok=True)
    return file


_SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK(id=1),
    grade INTEGER NOT NULL CHECK(grade IN (1,2,3)),
    goal TEXT NOT NULL,
    focus TEXT NOT NULL,
    vault TEXT,
    knowledge_base TEXT
);
CREATE TABLE IF NOT EXISTS progress (
    name TEXT PRIMARY KEY,
    mastery INTEGER CHECK(mastery BETWEEN 0 AND 100),
    attempts INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    topic TEXT NOT NULL,
    question_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    solution TEXT NOT NULL,
    has_image INTEGER NOT NULL,
    review TEXT NOT NULL,
    created TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS attempts_by_topic ON attempts(topic,id);
CREATE INDEX IF NOT EXISTS attempts_by_question ON attempts(question_id,id);
CREATE TABLE IF NOT EXISTS dialogue (
    id INTEGER PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    topic TEXT NOT NULL,
    message TEXT NOT NULL,
    response TEXT NOT NULL,
    created TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS dialogue_by_topic ON dialogue(topic,id);
"""


_MODEL_SCHEMA = """
CREATE TABLE IF NOT EXISTS tutor_model (
    id INTEGER PRIMARY KEY CHECK(id=1),
    choice TEXT NOT NULL,
    change_id TEXT NOT NULL
);
"""


_CHECK_SCHEMA = """
CREATE TABLE IF NOT EXISTS tutor_corrections (
    id TEXT PRIMARY KEY,
    attempt INTEGER NOT NULL UNIQUE REFERENCES attempts(id),
    question_id INTEGER NOT NULL,
    plan TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 0,
    last_input TEXT,
    credited INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS tutor_correction_question ON tutor_corrections(question_id);
"""


@contextmanager
def connect(*, write: bool = False):
    db = sqlite3.connect(_storage(), timeout=15)
    db.row_factory = sqlite3.Row
    try:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version < 3:
            schema = (_SCHEMA if version == 0 else "") + (_MODEL_SCHEMA if version < 2 else "")
            db.executescript(
                "BEGIN IMMEDIATE;\n" + schema + _CHECK_SCHEMA + "\nPRAGMA user_version=3;\nCOMMIT;"
            )
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    finally:
        db.close()


def encode(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def profile(db) -> dict | None:
    row = db.execute("SELECT * FROM profile WHERE id=1").fetchone()
    return dict(row) if row else None


def configure(db, grade: int, goal: str, focus: str) -> None:
    db.execute(
        """INSERT INTO profile(id,grade,goal,focus) VALUES (1,?,?,?)
        ON CONFLICT(id) DO UPDATE SET grade=excluded.grade,goal=excluded.goal,
        focus=excluded.focus,vault=NULL""",
        (grade, goal, focus),
    )


def progress(db) -> dict:
    return {r["name"]: dict(r) for r in db.execute("SELECT * FROM progress")}


def tried(db) -> dict:
    return dict(db.execute("SELECT question_id,count(*) FROM attempts GROUP BY question_id"))


def note(db, name: str, text: str, *, expected: str | None = None) -> None:
    if expected is not None:
        row = db.execute("SELECT note FROM progress WHERE name=?", (name,)).fetchone()
        if (row[0] if row else "") != expected:
            raise StaleEdit("笔记已经变化，请先复制草稿，刷新后合并最新笔记。")
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(text) > 4000 or "\x00" in text:
        raise ValueError("每个知识点的笔记最多 4000 字，不能含空字符。")
    db.execute(
        """INSERT INTO progress(name,note) VALUES(?,?)
        ON CONFLICT(name) DO UPDATE SET note=excluded.note""",
        (name, text),
    )


def record_evidence(db, grading: dict, allowed: list[str]) -> list[dict]:
    if grading["verdict"] == "ungraded":
        return []
    changes = []
    prior = progress(db)
    for name, score in grading["evidence"].items():
        if name not in allowed:
            continue
        entry = prior.get(name, {})
        before = entry.get("mastery")
        count = entry.get("attempts", 0)
        after = update_mastery(before, count, score)
        db.execute(
            """INSERT INTO progress(name,mastery,attempts) VALUES(?,?,?)
            ON CONFLICT(name) DO UPDATE SET mastery=excluded.mastery,attempts=excluded.attempts""",
            (name, after, count + 1),
        )
        changes.append({"name": name, "before": before, "after": after})
    return changes


def messages(db, topic: str) -> list[dict]:
    rows = db.execute(
        "SELECT message,response FROM dialogue WHERE topic=? ORDER BY id DESC LIMIT 20", (topic,)
    )
    history = []
    for row in reversed(rows.fetchall()):
        answer = json.loads(row["response"])
        history.extend(
            [
                {"role": "user", "content": row["message"]},
                {
                    "role": "assistant",
                    "content": answer["reply"],
                    "source": answer["source"],
                    "topic": answer["topic"],
                    "saved": bool(answer["addition"]),
                },
            ]
        )
    return history


def attempts(db, topics: list[str], limit: int = 20) -> list[dict]:
    if not topics:
        return []
    marks = ",".join("?" for _ in topics)
    rows = db.execute(
        f"""SELECT topic,title,solution,has_image,review,created
        FROM attempts AS a
        WHERE a.topic IN ({marks}) OR EXISTS (
            SELECT 1 FROM json_each(a.review, '$.changes') AS change
            WHERE json_extract(change.value, '$.name') IN ({marks})
        )
        ORDER BY a.id DESC LIMIT ?""",
        (*topics, *topics, limit),
    )
    return [
        {**dict(row), "review": json.loads(row["review"]), "has_image": bool(row["has_image"])}
        for row in rows
    ]


def correction_status(check: dict) -> dict:
    return {k: check[k] for k in ("stage", "method", "repair_errors", "transfer_errors", "origin")}


def current_checks(db, question_ids: set[int]) -> list[dict]:
    """Resume the latest verification, even beyond the 20-item feed."""
    rows = db.execute("""
        SELECT a.question_id,a.review
        FROM tutor_corrections c JOIN attempts a ON a.id=c.attempt
        WHERE NOT EXISTS (
            SELECT 1 FROM attempts b WHERE b.question_id=a.question_id AND b.id>a.id
            AND json_extract(b.review, '$.verdict') IN ('incorrect','partial','correct')
        )
        ORDER BY a.id DESC
    """)
    return [json.loads(row["review"]) for row in rows if row["question_id"] in question_ids]


def mistakes(db, topics: list[dict], questions: list[dict]) -> list[dict]:
    """One entry per available exercise, retaining only the latest missed feedback.

    An ungraded submission neither reopens nor resolves a mistake. Counting
    explicit verdicts avoids treating an unmeasured skill as a wrong answer.
    """
    available = {topic["name"] for topic in topics}
    bank = {question["id"]: question for question in questions}
    rows = db.execute("""
        WITH assessed AS (
            SELECT id,question_id,json_extract(review, '$.verdict') AS verdict
            FROM attempts
        ), per_question AS (
            SELECT question_id, max(id) AS latest,
                max(CASE WHEN verdict IN ('incorrect','partial') THEN id END) AS missed,
                sum(verdict IN ('incorrect','partial')) AS misses
            FROM assessed
            WHERE verdict IN ('correct','partial','incorrect')
            GROUP BY question_id
        )
        SELECT a.question_id,a.topic,a.review,p.misses,p.latest>p.missed AS corrected
        FROM per_question p JOIN attempts a ON a.id=p.missed
        ORDER BY p.latest DESC
    """)
    result = []
    for row in rows:
        item = bank.get(row["question_id"])
        if not item:
            continue
        review = json.loads(row["review"])
        measured = [change["name"] for change in review.get("changes", [])]
        # Keep the original topic if possible. After switching grade, only
        # show the same exercise on another skill if that skill was assessed.
        target = next(
            (
                name
                for name in (row["topic"], *measured)
                if name in available and name in item["tags"]
            ),
            None,
        )
        if target is None:
            continue
        title = item["title"]
        if item["source"] == "paper":
            title = f"{item['year']} · {item['paper']} · 第 {item['number']} 题"
        result.append(
            {
                "id": item["id"],
                "topic": target,
                "title": title,
                "feedback": review["feedback"][:500],
                "misses": row["misses"],
                "corrected": bool(row["corrected"]),
                **(
                    {"verification": correction_status(review["correction"])}
                    if "correction" in review
                    else {}
                ),
            }
        )
    return result


def replay(db, request_id: str, topic: str, question_id: int | None = None) -> dict | None:
    if question_id is None:
        row = db.execute(
            "SELECT topic,response FROM dialogue WHERE request_id=?", (request_id,)
        ).fetchone()
    else:
        row = db.execute(
            "SELECT topic,review,question_id FROM attempts WHERE request_id=?", (request_id,)
        ).fetchone()
    if row and (topic != row[0] or (question_id is not None and row[2] != question_id)):
        raise StaleEdit("该提交编号已用于其他内容，请重新提交。")
    return json.loads(row[1]) if row else None
