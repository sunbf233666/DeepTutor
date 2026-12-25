"""Readonly bridge between the practice bank, original drills and the maths curriculum."""

from contextlib import closing, contextmanager
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import sqlite3

from deeptutor.multi_user.context import get_current_user
from deeptutor.runtime.home import get_runtime_home
from deeptutor.services.workspace.context import current_workspace_id

from . import exam_bank
from .exam_schema import CURRICULUM
from .exam_sources import EXAM_SNAPSHOTS
from .tutor_drills import drills
from .tutor_lessons import lesson_for
from .tutor_mandatory_drills import mandatory_drills
from .tutor_method_drills import method_drills
from .tutor_readings import MANDATORY_READING
from .tutor_review_drills import review_drills

# Reviewed against the actual rendered question, not its filename, extracted
# formula text, year or database ID. Explanations are original. An edited image
# loses the local key until someone reviews it again.
_REVIEWED = {
    "22b5dcb1e1410668750039356bc3ee9eed30e846bff50907121cbdc7cb85464e": (
        "24",
        "从首项到第 4 项跨过 3 个间隔，公差 d＝[5−(−1)]/3＝2。第 6 项为 9，前 6 项和为 6×(−1＋9)/2＝24。",
        "已知两项求等差数列的前六项和",
    ),
    "e2e2256a562cf640a34e1b4c53cd58e1e074175c593b36e8f47fcfcfeffe1eb1": (
        "95",
        "两条件化为 2a₁＋5d＝7 和 4a₁＋7d＝5。消元得到 d＝3，a₁＝−4。于是 a₁₀＝23，S₁₀＝5×(−4＋23)＝95。",
        "由两个线性条件求等差数列前十项和",
    ),
    "085db95206400de3fbebfb829927bffd08c501948c47e55ad1849276ff52a867": (
        "B",
        "六组和的均值为 108/6＝18，故首项为 18−5d/2。各排数都是奇数，组和为偶数且至少为 1＋3＝4。选项中只有 d＝4 满足。可配成 (1,7)、(3,9)、(3,13)、(5,15)、(5,19)、(11,17)。",
        "一百零八塔分组求和后的等差数列公差",
    ),
    "0219c4f9e3a726ca8efcb65f66eaea82dac7238bb67d45fd626e0fda45c9087e": (
        "D",
        "导数为 5＋8/x，在 x＝1 时切线斜率是 13。代入切点得到 y−5＝13(x−1)，即 y＝13x−8。",
        "求含自然对数的曲线在给定点的切线",
    ),
    "f89b039e13c5f3bef54cecb3d561e2102b6fa47c3b0ddbd74bc5eb76f78e86d7": (
        "D",
        "代入公共点得到 p₁＝8，p₂＝1。两焦点分别为 (4,0)、(0,1/2)，相距 √(16＋1/4)＝√65/2。",
        "两条抛物线的焦点间距离",
    ),
    "07fbc6de828c91cc72623a498c0609b3e732f17d6cc1c8f32d715ceb98ddf267": (
        "B",
        "在取得最大值的点，分子等于非零的分母，且导数为 0。代入商的求导公式可得 eˣ＝1，故 x＝0，a＝1。由 eˣ≥1＋x 可验证此时函数值确实不超过 1。",
        "由分式函数的最大值求指数项参数",
    ),
    "5f901e22e31379e6ab18728f53a25018fdb9b50bd9855f97313191c765998dca": (
        "A",
        "全集的每个坐标取值关于 0 对称，所有点的坐标和合计为 0。去掉 (1,1,1) 后，剩余 63 个等可能结果的值合计为 −3，故期望为 −3/63＝−1/21。",
        "空间点集上坐标和的数学期望",
    ),
    "048a0cfcd4d56501e03535a072a98750a7173100570f9415d89d00074340c8aa": (
        "B",
        "代入 (1,0) 得 a²＝1。代入另一点得 7/4−9/b²＝1，解得 b²＝12。两条渐近线的斜率为 ±b/a＝±2√3。",
        "由两点确定双曲线的渐近线",
    ),
    "2562c75ad7624759c75f327d00b5f2c74853b77d083b94545a32a805139139bb": (
        "B",
        "双曲线的半虚轴长为 2，渐近线的斜率绝对值为 2/a。令 2/a＝2/3，得到 a＝3。",
        "由渐近线斜率求实半轴长",
    ),
    "dece3dad89e4b527d6e2fa49c726a78ce4fdab60521bbea6afcff92756fa4e11": (
        "A",
        "得到 x² 要从 7 个括号中选 4 个取 −√x，另 3 个取 a。系数为 C(7,4)a³＝35a³。由 35a³＝280 得 a＝2。",
        "由二项展开式系数反求参数",
    ),
    "70e9fdd070f85a70d6acb3403310547e13aae81d1984d2dd62fa2f4566a585f1": (
        "0",
        "圆心 (2,2) 到直线的距离等于半径 2，所以 |2a＋2|/√(a²＋1)＝2。平方得 (a＋1)²＝a²＋1，解得 a＝0。",
        "由直线与圆相切确定直线参数",
    ),
    "dffba592525c396bc1b5af325f151874ba11ea0d73347bd8446a1df37639f6d3": (
        "C",
        "先决定甲乙在 A 组还是 B 组，有 2 种。再从丙丁中选 1 人、从其余 4 人中选 1 人加入该组。另一组自动确定，共 2×2×4＝16 种。",
        "两个技术攻关组的人员分配",
    ),
    "411839bb00f50df8eb3fcea94be651349a12ea6cb17467f740905f2a38b0c937": (
        "D",
        "虚轴长与实轴长之比为 b/a＝√7。双曲线满足 e²＝1＋b²/a²＝8，离心率取正，得到 e＝2√2。",
        "由双曲线虚实轴长之比求离心率",
    ),
    "4da593515994ee57f772ae40ef54b4daef56546d90436380d9950c776e376caa": (
        "3/2",
        "由上下对称得 |AF₂|＝5。直角三角形 AF₁F₂ 中，2c＝√(13²−5²)＝12。由两条焦半径之差得 2a＝13−5＝8，故 e＝12/8＝3/2。",
        "由双曲线的焦距与焦半径求离心率",
    ),
}

# Printed section starts in the local PEP A elective PDFs. The first five
# PDF pages precede the first printed page in these three editions.
_READING = {
    name: (volume, page + 5)
    for volume, page, topics in (
        ("一", 26, "空间向量法 异面直线所成角 线面角 二面角 空间距离"),
        ("一", 51, "直线斜率 两直线的夹角"),
        ("一", 59, "直线方程"),
        ("一", 70, "点到直线的距离 两点间距离"),
        ("一", 82, "圆的方程"),
        ("一", 91, "直线与圆的位置关系 圆的切线 弦长 圆与圆的位置关系"),
        ("一", 105, "椭圆标准方程 轨迹方程"),
        ("一", 109, "直线与圆锥曲线 解析几何最值"),
        ("一", 112, "离心率 椭圆的几何性质"),
        ("一", 118, "双曲线标准方程 双曲线的几何性质 双曲线渐近线"),
        ("一", 130, "抛物线定义 抛物线标准方程"),
        ("二", 2, "数列通项 递推数列 数列不等式"),
        ("二", 12, "等差数列"),
        ("二", 20, "前n项和 数列分组"),
        ("二", 35, "数列求和"),
        ("二", 27, "等比数列"),
        ("二", 59, "切线方程"),
        ("二", 72, "导数运算"),
        ("二", 84, "导数与单调性 导数证明不等式"),
        ("二", 90, "导数与极值 导数与最值"),
        ("三", 2, "分类加法计数原理 分步乘法计数原理"),
        ("三", 14, "排列 组合"),
        ("三", 29, "二项式定理 二项展开式系数"),
        ("三", 44, "条件概率 全概率公式"),
        ("三", 56, "离散型随机变量分布列"),
        ("三", 62, "数学期望"),
        ("三", 72, "二项分布"),
        ("三", 83, "正态分布"),
        ("三", 124, "列联表 独立性检验"),
    )
    for name in topics.split()
}


def textbook(topic: str) -> tuple[Path, int] | None:
    """Resolve a known local book and a one-based PDF page, never a supplied path."""
    mandatory = MANDATORY_READING.get(topic)
    entry = mandatory or _READING.get(topic)
    if not entry or not get_current_user().is_admin or current_workspace_id():
        return None
    volume, page = entry
    root = get_runtime_home().parent / "教材资源" / "高中数学·人教A版"
    series = "必修" if mandatory else "选择性必修"
    path = root / f"普通高中教科书·数学（A版）{series} 第{volume}册.pdf"
    if not path.is_file() or path.resolve() != path.absolute():
        return None
    return path, page


@contextmanager
def _read(path: Path):
    """Avoid creating a local bank, doing migrations, or pinning sqlite handles."""
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        yield db


def curriculum(grade: int) -> list[dict]:
    """Grade 11 focuses on electives. Grade 12 also reviews earlier/custom topics."""
    if grade not in (1, 2, 3):
        raise ValueError("年级应为高一、高二或高三。")
    prefix = {1: "必修", 2: "选择性必修", 3: ""}[grade]
    headings = {
        name: (book, chapter)
        for book, _, chapter, topics in CURRICULUM
        if book.startswith(prefix)
        for name in topics.split()
    }
    if grade == 3:
        path = exam_bank.bank_path().resolve()
        if path.is_file():
            with _read(path) as db:
                for name, book, chapter in db.execute("""
                    SELECT k.name, c.volume, c.title FROM knowledge_points k
                    JOIN chapters c ON c.id=k.chapter_id ORDER BY c.id,k.id
                """):
                    headings.setdefault(name, (book, chapter))
    return [
        {"name": name, "book": book, "chapter": title, "lesson": lesson_for(name)}
        for name, (book, title) in headings.items()
    ]


def _version(path: Path):
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


@lru_cache(maxsize=8)
def _paper_rows(path: Path, version: tuple, wal_version: tuple | None) -> tuple[dict, ...]:
    # The absolute workspace path and both file versions key the snapshot.
    # Recheck images only after a write. Keep no PNGs or open connections.
    with _read(path) as db:
        db.row_factory = sqlite3.Row
        records = {}
        for row in db.execute("""
            SELECT q.id, q.kind, q.title, q.search_text AS text,
                   p.name AS paper, q.number, p.year, p.sha256
            FROM questions q JOIN papers p ON p.id=q.paper_id
            WHERE q.id>0 ORDER BY p.year DESC, p.id DESC, q.number
        """):
            item = dict(row, tags=[], source="paper", answer="", explanation="")
            if item.pop("sha256") in EXAM_SNAPSHOTS:
                item["gaokao"] = True
            records[row["id"]] = item
        for qid, tag in db.execute("""
            SELECT r.question_id, k.name FROM question_knowledge r
            JOIN knowledge_points k ON k.id=r.knowledge_id
            ORDER BY r.question_id, r.is_primary DESC, k.id
        """):
            if qid in records:
                records[qid]["tags"].append(tag)
        for qid, png in db.execute("""
            SELECT i.question_id, i.png FROM question_images i
            JOIN questions q ON q.id=i.question_id
            WHERE q.kind IN ('单选题','填空题') AND length(i.png)<=1048576
        """):
            digest = sha256(png).hexdigest()
            key = _REVIEWED.get(digest)
            if key and qid in records:
                answer, explanation, *title = key
                item = records[qid]
                if item["kind"] == ("单选题" if answer in "ABCD" else "填空题"):
                    item.update(source="curated", answer=answer, explanation=explanation)
                    if title:
                        item["title"] = title[0]
                        item["reviewed_hash"] = digest
        if db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='personal_answer_keys'"
        ).fetchone():
            for qid, value in db.execute("SELECT question_id,answer FROM personal_answer_keys"):
                item = records.get(qid)
                if item and item["source"] == "paper":
                    answer = exam_bank.personal_answer(item["kind"], value)
                    if answer:
                        item.update(answer=answer, personal_key=True)
        return tuple(item for item in records.values() if item["tags"])


def questions() -> list[dict]:
    """Use negative IDs for drills and preserve the positive IDs of scoped papers."""
    result = [
        dict(item, source="drill", paper="原创练习", number=-item["id"], year=None)
        for item in (*drills(), *mandatory_drills(), *review_drills(), *method_drills())
    ]
    path = exam_bank.bank_path().resolve()
    version = _version(path)
    if version is not None:
        rows = _paper_rows(path, version, _version(Path(str(path) + "-wal")))
        for item in rows:
            # Options in imported questions are part of the original image.
            result.append(dict(item, tags=item["tags"].copy(), options=[]))
    return result


def question_image(id: int) -> bytes | None:
    """Only a paper in the current account and workspace can supply this crop."""
    if id <= 0:
        return None
    path = exam_bank.bank_path().resolve()
    if not path.is_file():
        return None
    with _read(path) as db:
        row = db.execute("SELECT png FROM question_images WHERE question_id=?", (id,)).fetchone()
        return row[0] if row else None
