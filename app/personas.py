"""话题池：按分类组织，供抽签与评测使用（角色数据见 characters.py）。"""
from __future__ import annotations

import random

TOPIC_CATEGORIES: dict[str, list[str]] = {
    "生活": [
        "豆腐脑该吃甜的还是咸的？",
        "工资涨了到底要不要请客？",
        "熬夜是因为放不下手机，还是放不下白天？",
        "香菜到底是美食还是毒药？",
        "吃自助餐到底该不该只拿贵的？",
        "猫和狗到底谁才是人类最好的朋友？",
    ],
    "校园": [
        "早八到底算不算大学必修课？",
        "大学生该不该谈恋爱？",
        "朋友圈该不该屏蔽父母？",
        "周一到周五，哪天最让人绝望？",
    ],
    "脑洞": [
        "先有鸡还是先有蛋？",
        "如果明天世界末日，今天还要不要上班？",
        "如果给你一个亿，你会选择上班还是不上班？",
        "如果人类可以永生，世界会更好还是更糟？",
        "如果可以穿越，你想去哪个时代？",
    ],
    "职场": [
        "毕业该去大城市卷，还是回小城市躺平？",
        "该不该给好朋友打工？",
        "加班到底该不该给钱？",
        "老板画的饼到底能不能吃？",
    ],
    "科技": [
        "如果 AI 会写诗，人类还需要背古诗吗？",
        "AI 会取代人类的工作吗？",
        "自动驾驶该不该为事故负责？",
        "人类应该把记忆上传到云端吗？",
    ],
}

TOPICS: list[str] = [t for topics in TOPIC_CATEGORIES.values() for t in topics]


def random_topic(category: str | None = None) -> str:
    if category and category in TOPIC_CATEGORIES:
        return random.choice(TOPIC_CATEGORIES[category])
    return random.choice(TOPICS)
