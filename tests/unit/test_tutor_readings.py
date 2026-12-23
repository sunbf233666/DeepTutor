"""Check mandatory reading links without installing or redistributing PEP A PDFs."""

from deeptutor.services.practice.exam_schema import CURRICULUM
from deeptutor.services.practice.tutor_readings import MANDATORY_READING


def test_every_mandatory_topic_links_to_its_own_volume():
    volumes = {"必修第一册": "一", "必修第二册": "二"}
    expected = {
        topic: volumes[book]
        for book, _, _, topics in CURRICULUM
        if book in volumes
        for topic in topics.split()
    }
    assert len(expected) == 74
    assert {name: entry[0] for name, entry in MANDATORY_READING.items()} == expected
    # Bounds exclude the seven front-matter pages and both end-of-book indexes.
    for volume, page in MANDATORY_READING.values():
        assert type(page) is int
        assert 8 <= page < {"一": 265, "二": 276}[volume]


def test_pdf_page_numbers_include_the_front_matter_once():
    # Representative printed anchors from all ten chapters, checked against the PDFs.
    printed = {
        "并集": ("一", 10),
        "交集": ("一", 11),
        "不等式的性质": ("一", 41),
        "分段函数": ("一", 68),
        "抽象函数": ("一", 101),
        "复合函数": ("一", 131),
        "函数零点": ("一", 142),
        "二倍角公式": ("一", 221),
        "正弦定理": ("二", 46),
        "共轭复数": ("二", 72),
        "球与多面体": ("二", 120),
        "频率分布直方图": ("二", 196),
        "频率估计概率": ("二", 256),
    }
    for topic, (volume, page) in printed.items():
        assert MANDATORY_READING[topic] == (volume, page + 7)
