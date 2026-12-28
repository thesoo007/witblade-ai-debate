"""语义级质检：用 LLM 检查发言是否跑题 / 出戏 / 语义复读 / 反驳不相关。

设计原则：fail-open——质检本身出错时不阻断辩论，只当作通过，
避免因为质检调用失败让整场演示翻车。默认关闭，由会话/评测显式开启。
"""
from __future__ import annotations

import json
import logging

from . import config, llm
from .utils import extract_json_object

logger = logging.getLogger(__name__)

_SYSTEM = """你是辩论质检员，只判断、不重写。检查一段辩手发言是否存在以下问题：

1. off_topic：跑题，没有围绕当前辩题；
2. out_of_character：明显不符合该辩手的人设、身份或说话方式；
3. repetition：整段主要论点、论据或推理与之前某轮高度重合、且没有带来新论据或新角度。同一立场的正常重申、补充论据、换一个新例子不算；
4. irrelevant_rebuttal：rebuttal_to 指向的论点与当前反驳内容不相关（如果是立论/结辩、没有 rebuttal_to，忽略此项）。

要求：
- 不要因为措辞相近就判 repetition，要看核心论点是否真的重复、是否带来新内容；
- 只输出一个合法 JSON 对象，不要 markdown 代码块，不要多余文字；
- issues 里只放上面四个英文代码之一，最多 4 个；
- 没有问题时 issues 为空数组，passed 为 true。

JSON 格式：
{"passed": true, "issues": [], "reason": "简短中文原因"}"""


def build_quality_messages(
    persona: dict,
    topic: str,
    turn: dict,
    recent_text: str = "",
    ledger_text: str = "",
) -> list[dict]:
    candidate = {
        "stance": turn.get("stance", persona.get("side", "")),
        "stage": turn.get("stage", ""),
        "claim": turn.get("claim", ""),
        "evidence": turn.get("evidence", ""),
        "warrant": turn.get("warrant", ""),
        "impact": turn.get("impact", ""),
        "attack_type": turn.get("attack_type"),
        "argument": turn.get("argument", ""),
        "rebuttal_to": turn.get("rebuttal_to"),
        "one_liner": turn.get("one_liner", ""),
    }
    user = f"""话题：{topic}

【辩手人设】
{persona.get('name', '辩手')}（{persona.get('title', persona.get('style', ''))}）
性格与说话方式：{persona.get('traits', '')}
口头禅：{persona.get('catchphrase', '')}

【本轮拟定发言】
{json.dumps(candidate, ensure_ascii=False)}

【论点账本（核对 rebuttal_to）】
{ledger_text or "（暂无）"}

【最近发言】
{recent_text or "（暂无）"}

请判断这段发言是否通过质检，只输出 JSON。"""
    return [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": user},
    ]


async def check_turn_quality(
    persona: dict,
    topic: str,
    turn: dict,
    recent_text: str = "",
    ledger_text: str = "",
) -> dict:
    """返回 {"passed": bool, "issues": [...], "reason": str}。质检失败时 fail-open。"""
    if config.MOCK:
        return {"passed": True, "issues": [], "reason": "mock"}
    try:
        messages = build_quality_messages(
            persona, topic, turn, recent_text=recent_text, ledger_text=ledger_text
        )
        text = await llm.chat_json(messages, temperature=0.0, max_tokens=220)
        data = extract_json_object(text)
        passed = bool(data.get("passed", True))
        raw_issues = data.get("issues")
        issues = []
        if isinstance(raw_issues, list):
            issues = [str(x) for x in raw_issues][:4]
        reason = str(data.get("reason") or "")
        return {"passed": passed, "issues": issues, "reason": reason}
    except Exception as exc:
        logger.warning("语义质检调用失败，按通过处理：%s", exc)
        return {"passed": True, "issues": [], "reason": f"质检跳过：{exc}"}
