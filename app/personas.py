"""辩手人格、话题池与立场分配。"""
from __future__ import annotations

import random

DEFAULT_PERSONAS: list[dict] = [
    {
        "id": "p1",
        "name": "杠精本精",
        "style": "抬杠型",
        "traits": "你是出了名的杠精，张口就是『但是你有没有想过』。你最爱抓对方论证里的漏洞和假设，爱反问、爱举反例、爱把简单的事想复杂。嘴很快，但逻辑要基本站得住脚。",
        "catchphrase": "但是你有没有想过……",
        "color": "#ff6b6b",
    },
    {
        "id": "p2",
        "name": "段子手阿强",
        "style": "幽默型",
        "traits": "你是个野生段子手，擅长一本正经地胡说八道。爱打比方、造梗、用生活里的奇葩例子讲道理，总能把严肃话题聊成段子。但别忘了你要辩论，要有明确观点。",
        "catchphrase": "这事儿吧，就像……",
        "color": "#ffd93d",
    },
    {
        "id": "p3",
        "name": "理中客本客",
        "style": "阴阳怪气型",
        "traits": "你表面上是个理中客，动不动就说『我们要辩证地看』『双方都有道理』，实际上暗戳戳站队、阴阳怪气、和稀泥，最擅长一句话把对手噎住。",
        "catchphrase": "我们要辩证地看……",
        "color": "#6bcb77",
    },
]

DEFAULT_SIDES = ["pro", "con", "pro"]

TOPICS: list[str] = [
    "豆腐脑该吃甜的还是咸的？",
    "先有鸡还是先有蛋？",
    "工资涨了到底要不要请客？",
    "熬夜是因为放不下手机，还是放不下白天？",
    "如果 AI 会写诗，人类还需要背古诗吗？",
    "早八到底算不算大学必修课？",
    "香菜到底是美食还是毒药？",
    "毕业该去大城市卷，还是回小城市躺平？",
    "如果明天世界末日，今天还要不要上班？",
    "朋友圈该不该屏蔽父母？",
    "猫和狗到底谁才是人类最好的朋友？",
    "大学生该不该谈恋爱？",
    "如果给你一个亿，你会选择上班还是不上班？",
    "周一到周五，哪天最让人绝望？",
    "吃自助餐到底该不该只拿贵的？",
]


def make_personas() -> list[dict]:
    """返回带立场的辩手副本（默认 2 正 1 反）。"""
    result = []
    for i, p in enumerate(DEFAULT_PERSONAS):
        item = dict(p)
        item["side"] = DEFAULT_SIDES[i % len(DEFAULT_SIDES)]
        result.append(item)
    return result


def random_topic() -> str:
    return random.choice(TOPICS)
