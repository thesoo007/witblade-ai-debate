"""话题分类测试。"""
from app.personas import TOPICS, TOPIC_CATEGORIES, random_topic


def test_topic_categories_cover_topics():
    all_from_categories = [t for topics in TOPIC_CATEGORIES.values() for t in topics]
    assert set(TOPICS) == set(all_from_categories)
    assert len(TOPICS) == len(set(TOPICS))  # 不重复
    assert TOPIC_CATEGORIES  # 至少有一个分类
    for name, topics in TOPIC_CATEGORIES.items():
        assert topics, f"分类 {name} 为空"


def test_random_topic_respects_category():
    for name, topics in TOPIC_CATEGORIES.items():
        for _ in range(5):
            assert random_topic(name) in topics
    assert random_topic() in TOPICS
