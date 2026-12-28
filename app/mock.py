"""离线 mock 模式：不调用真实 API，也能完整演示一场辩论。

用途：
1. 无网络/现场断网时的兜底演示；
2. 跑通编排逻辑与前端，不必消耗真实调用。
"""
from __future__ import annotations

import json

_OPENING = {
    "p1": "但是你有没有想过…… {name}今天只干一件事：抬杠。{topic}？先问一句，谁规定的？谁说的就一定对？我偏偏要换个角度：{side_cn}才是更站得住的那个。第{seq}个理由，越琢磨越有意思。",
    "p2": "这事儿吧，就像…… {name}举个栗子：{topic}，听着像送分题，其实是个送命题。可要我说，{side_cn}至少能把道理说明白。第{seq}回合，我先笑为敬。",
    "p3": "我们要辩证地看…… {name}先声明：我不是和稀泥。{topic}这事双方都有道理，但仔细一比，{side_cn}更讲得通。第{seq}个维度，咱们慢慢盘。",
}

# 每位辩手多个辩论模板，按该辩手的第几次发言轮换，避免跨轮重复
_DEBATE = {
    "p1": [
        "对方辩友这逻辑，{name}我不服。第{seq}回合，我就问一句：如果{side_cn}真没道理，那之前那些反例怎么解释？这不明摆着自相矛盾吗？",
        "等会等会，{name}我得抬个杠。你说得轻巧，可{side_cn}的立场你连前提都没交代清楚。第{seq}个问题：凭什么？",
        "我又要杠了：对方辩友刚才那句话，前后是不是打架了？{name}建议你回去盘一盘逻辑。第{seq}回合，这波我站{side_cn}。",
    ],
    "p2": [
        "哈哈，{name}我先笑一下再反驳。你这套说法要是成立，那{topic}就不用吵了。说白了，{side_cn}才是那个更接地气的答案。",
        "这事儿吧，就像吃火锅不蘸料——对方辩友少了点味道。{name}第{seq}次说：{side_cn}更靠谱。",
        "别急，{name}用个比方：你这逻辑就像拿拖鞋接水，漏得到处都是。第{seq}回合，我还是站{side_cn}。",
    ],
    "p3": [
        "我理解对方辩友的意思，但{name}还是要说：双方都有道理，不过仔细一掂量，{side_cn}显然更靠谱。第{seq}回合，阴阳怪气一下不过分吧？",
        "我们辩证地看：对方辩友说的不能说全错，但{name}只能说——{side_cn}赢面更大。第{seq}轮，懂的都懂。",
        "白水话讲完了，{name}补一句：{side_cn}这边至少讲得通。第{seq}回合，不自证一下都对不起观众。",
    ],
}

_CLOSING = {
    "p1": "{name}最后再杠一句：{topic}这题，{side_cn}的理由一条条摆在这儿，对方辩友一个都没正面接。服不服？",
    "p2": "{name}用段子收个尾：{topic}这事，{side_cn}就像奶茶里加的那勺糖——不一定最正确，但一定最上头。投票吧！",
    "p3": "{name}总结一下：辩证地看，{side_cn}更讲得通。嘴仗打了这么久，大家心里应该有数了。谢谢，记得给我投票。",
}

_ONE_LINERS = {
    "p1": "对方辩友，逻辑呢？",
    "p2": "这事儿吧，就像…… 懂得都懂。",
    "p3": "我们要辩证地看，但这次我站{side_cn}。",
}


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
    pid = persona["id"]
    name = persona["name"]

    target = None
    if stage == "debate":
        others = [c for c in claims if c["speaker"] != pid]
        if others:
            target = others[-1]

    if stage == "opening":
        claim = f"{name}先亮明观点：{topic}这题，{side_cn}更站得住脚。"
        argument = _OPENING.get(pid, _OPENING["p1"]).format(
            name=name, topic=topic, side_cn=side_cn, seq=seq
        )
    elif stage == "debate":
        if target is not None:
            claim = f"{name}不同意{target['speaker_name']}刚才那套说法。"
        else:
            claim = f"{name}再补一刀：{side_cn}的道理还没讲透。"
        variants = _DEBATE.get(pid, _DEBATE["p1"])
        template = variants[variant % len(variants)]
        argument = template.format(
            name=name, topic=topic, side_cn=side_cn, seq=seq
        )
    else:
        claim = f"{name}最后收个尾：{side_cn}才是答案。"
        argument = _CLOSING.get(pid, _CLOSING["p1"]).format(
            name=name, topic=topic, side_cn=side_cn, seq=seq
        )

    one_liner = _ONE_LINERS.get(pid, "懂的都懂。").format(side_cn=side_cn)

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
    name = next((p["name"] for p in personas if p["id"] == best), best)
    verdict = {
        "scores": scores,
        "best_debater": best,
        "golden_lines": [
            "对方辩友，逻辑呢？",
            "这事儿吧，就像…… 懂得都懂。",
            "我们要辩证地看，但这次我站正方。",
        ],
        "verdict": f"这一局嘴仗打得比逻辑还热闹，主持人宣布：最佳辩手是——{name}！",
        "summary": "整场辩论有来有回，双方都在努力接招，观众投票也把气氛拉满了。",
    }
    return json.dumps(verdict, ensure_ascii=False)
