"""离线 mock 模式：不调用真实 API，也能完整演示一场辩论。

角色更换后，mock 文本改为按角色字段动态生成，不再写死某几个人。
"""
from __future__ import annotations

import json


def _speaker_name(persona: dict) -> str:
    return str(persona.get("nickname") or persona.get("name") or "辩手")


_OPENING = [
    "{name}先亮个相：{topic}这题，{side_cn}至少站得住脚。{catch}",
    "我的观点很简单：{topic}这事，{side_cn}更讲得通。{name}把话放这儿。{catch}",
]

_DEBATE = [
    "{name}不同意{target}刚才那套说法。第{seq}回合，我就问一句：如果{side_cn}真没道理，那反例怎么解释？{catch}",
    "等等，{name}得抬个杠：对方辩友的说辞，前后是不是打架了？第{seq}回合，这波我站{side_cn}。",
    "{name}用个比方：对方辩友的逻辑就像拿拖鞋接水，漏得到处都是。第{seq}回合，我还是站{side_cn}。",
]

_CLOSING = [
    "{name}最后收个尾：{topic}这题，{side_cn}的理由一条条摆在这儿，对方辩友一个都没正面接。",
    "{name}总结一下：嘴仗打了这么久，{side_cn}至少没输在气场上。投票吧！",
]


def mock_turn_text(
    stage: str,
    persona: dict,
    topic: str,
    claims: list[dict],
    seq: int,
    variant: int = 0,
) -> str:
    side = persona["side"]
    side_cn = "正方" if side == "pro" else "反方"
    name = _speaker_name(persona)
    catch = persona.get("catchphrase", "")

    target = None
    if stage == "debate":
        others = [c for c in claims if c["speaker"] != persona["id"]]
        if others:
            target = others[-1]

    if stage == "opening":
        claim = f"{name}先亮明观点：{topic}这题，{side_cn}更站得住脚。"
        tpl = _OPENING[variant % len(_OPENING)]
        argument = tpl.format(
            name=name, topic=topic, side_cn=side_cn, catch=catch
        ).strip()
    elif stage == "debate":
        target_name = target["speaker_name"] if target else "对方辩友"
        claim = f"{name}不同意{target_name}刚才那套说法。"
        tpl = _DEBATE[variant % len(_DEBATE)]
        argument = tpl.format(
            name=name,
            topic=topic,
            side_cn=side_cn,
            seq=seq,
            target=target_name,
            catch=catch,
        ).strip()
    else:
        claim = f"{name}最后收个尾：{side_cn}才是答案。"
        tpl = _CLOSING[variant % len(_CLOSING)]
        argument = tpl.format(
            name=name, topic=topic, side_cn=side_cn, catch=catch
        ).strip()

    one_liner = (
        f"{name}：站{side_cn}，不亏。"
        if variant % 2 == 0
        else f"这就是{name}的立场。"
    )
    turn = {
        "stage": stage,
        "stance": side,
        "claim": claim,
        "argument": argument,
        "rebuttal_to": target["id"] if target else None,
        "one_liner": one_liner,
        "confidence": 0.75,
    }
    return json.dumps(turn, ensure_ascii=False)


def mock_verdict_text(personas: list[dict], votes: dict) -> str:
    scores = []
    for i, p in enumerate(personas):
        logic = 30 + (i * 4) % 10
        eloquence = 22 + (i * 3) % 8
        humor = 14 + (i * 5) % 7
        presence = 6 + i % 5
        scores.append(
            {
                "debater_id": p["id"],
                "logic": logic,
                "eloquence": eloquence,
                "humor": humor,
                "presence": presence,
                "total": logic + eloquence + humor + presence,
            }
        )
    best = max(scores, key=lambda s: s["total"])["debater_id"]
    name = next((p.get("name") for p in personas if p["id"] == best), best)
    verdict = {
        "scores": scores,
        "best_debater": best,
        "golden_lines": [
            "等等，你刚才说……",
            "从来如此，便对么？",
            "让我们先做一个思想实验……",
        ],
        "verdict": f"这一局嘴仗打得比逻辑还热闹，主持人宣布：最佳辩手是——{name}！",
        "summary": "整场辩论有来有回，双方都在努力接招，观众投票也把气氛拉满了。",
    }
    return json.dumps(verdict, ensure_ascii=False)


def mock_host_comment(round_no: int, topic: str, personas: list[dict]) -> str:
    names = [p.get("name") for p in personas[:2]]
    first = names[0] if names else "各位"
    last = names[-1] if names else "对手"
    comment = (
        f"第{round_no}轮打完，{first}的嘴还是那么硬，"
        f"{last}也没接住几个问题——先别急着投票！"
    )
    return json.dumps({"comment": comment}, ensure_ascii=False)


def mock_character_draft(name: str) -> str:
    """离线模式下生成一份通用角色人设草稿。"""
    name = str(name or "神秘来宾")
    data = {
        "supported": True,
        "reason": "离线 mock 角色",
        "character": {
            "name": name,
            "nickname": "小名",
            "title": "神秘来宾",
            "era": "未知时空",
            "tagline": "来自未知时空的辩手",
            "style": "神秘型",
            "traits": "爱讲谜语，擅长把问题绕回对方身上。",
            "catchphrase": "这事儿，且听我慢慢道来……",
            "core_ideas": "来历成谜，观点常出人意料。",
            "debate_tendency": "不按常理出牌，喜欢反问。",
            "weakness": "一被追问来历就露馅。",
            "color": "#22c7b8",
            "avatar": {
                "bg": "#dff8f4",
                "skin": "#ffd9b8",
                "hair": "short",
                "hair_color": "#2b2b3a",
                "beard": "none",
                "mustache": False,
                "glasses": False,
                "outfit": "#22c7b8",
                "accessory": "question",
                "expression": "smirk",
            },
        },
    }
    return json.dumps(data, ensure_ascii=False)
