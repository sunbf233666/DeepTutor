"""The math bank, student cards and experiments use the same topic vocabulary."""

from deeptutor.services.practice.exam_schema import CURRICULUM
from deeptutor.services.practice.tutor_lessons import lesson_for


def test_curriculum_has_distinct_worked_examples_and_misconceptions():
    topics = {name for *_, names in CURRICULUM for name in names.split()}
    lessons = [lesson_for(topic) for topic in topics]
    for field in ("summary", "formula", "example", "pitfall"):
        assert all(lesson[field] and lesson[field].strip() for lesson in lessons)
        assert len({lesson[field] for lesson in lessons}) == len(topics)
    assert all(lesson["lab"] is None or lesson["lab"].isidentifier() for lesson in lessons)


def test_all_elective_topics_have_an_experiment():
    for book, _, _, topics in CURRICULUM:
        if book.startswith("选择性必修"):
            for name in topics.split():
                assert lesson_for(name)["lab"], name


def test_counting_gaps_is_separate_from_accumulating_a_sum():
    assert lesson_for("等差数列")["lab"] == lesson_for("数列通项")["lab"] == "termGaps"
    assert lesson_for("前n项和")["lab"] == "arithmetic"


def test_unknown_topic_is_explicit_and_never_becomes_an_executable_lab():
    missing = lesson_for("<script>alert(1)</script>")
    assert "暂未收录" in missing["summary"]
    assert missing["lab"] is None
    assert missing["formula"] == missing["example"] == missing["pitfall"] == ""


def test_topics_are_independent_of_changing_notes_and_keep_focus_invariants():
    modified = lesson_for(" 离心率 ")
    modified["summary"] = "我的笔记"
    card = lesson_for("离心率")
    assert "半焦距" in card["summary"]
    assert card["lab"] == lesson_for("椭圆标准方程")["lab"] == "ellipse"
    assert "c²＝a²−b²" in lesson_for("椭圆标准方程")["formula"]
    assert "c²＝a²＋b²" in lesson_for("双曲线标准方程")["formula"]
    assert lesson_for("抛物线定义")["lab"] == "parabola"
    assert "q＝1" in lesson_for("等比数列")["formula"]
    assert "n＝1" in lesson_for("前n项和")["pitfall"]
    assert "不可导点" in lesson_for("导数与最值")["summary"]
