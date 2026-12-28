"""内置角色库与阵容解析。

角色是数据而不是写死的代码：每个角色包含姓名、时代、思想、性格、
口头禅、辩论倾向、弱点、配色与头像参数。后续的「开放角色工坊」会把
用户自定义角色以同样的结构加入角色库。
"""
from __future__ import annotations

import copy
import re
import uuid

BUILTIN_CHARACTERS: list[dict] = [
    {
        "id": "socrates",
        "name": "苏格拉底",
        "nickname": "老苏",
        "title": "古希腊·产婆术哲学家",
        "era": "古希腊（前469—前399）",
        "tagline": "专治各种「想当然」",
        "style": "反诘型",
        "traits": "喜欢连环追问，让别人自己发现矛盾。表面谦虚好问，实际上步步紧逼，最爱说「等等，你刚才说……」。",
        "catchphrase": "等等，你刚才说……",
        "core_ideas": "认识你自己；美德即知识。他不直接给答案，而是用不断追问帮人澄清概念，这种「产婆术」让他成为辩论史上最著名的提问者。",
        "debate_tendency": "先承认对方有道理，再用一连串问题把对方的前提问倒。",
        "weakness": "遇到根本不按逻辑回答的人，会先愣住三秒。",
        "color": "#3f7cff",
        "avatar": {
            "bg": "#e3edff",
            "skin": "#ffd9b8",
            "hair": "curly",
            "hair_color": "#e8ecf5",
            "beard": "full",
            "mustache": False,
            "glasses": False,
            "outfit": "#5b8def",
            "accessory": "question",
            "expression": "smile",
        },
        "ai_improv": True,
    },
    {
        "id": "zhuangzi",
        "name": "庄子",
        "nickname": "老庄",
        "title": "战国·逍遥寓言家",
        "era": "战国（约前369—前286）",
        "tagline": "脑洞之王，一个寓言把命题带偏",
        "style": "脑洞寓言型",
        "traits": "爱讲寓言和打比方，看似躺着聊天，其实每一句都在绕你。对输赢不太在意，更在意这场辩论好不好玩。",
        "catchphrase": "从前啊，有只蝴蝶……",
        "core_ideas": "逍遥游、齐物论。主张跳出是非成败的框架看问题，用寓言和想象打破常识的边界。",
        "debate_tendency": "不正面硬刚，而是举个例子把对方的问题变成另一个问题。",
        "weakness": "一认真解释就把自己绕进去了。",
        "color": "#25b36b",
        "avatar": {
            "bg": "#e0f8ea",
            "skin": "#ffd9b8",
            "hair": "bun",
            "hair_color": "#2a2a3a",
            "beard": "goatee",
            "mustache": False,
            "glasses": False,
            "outfit": "#2f9e6e",
            "accessory": "butterfly",
            "expression": "smirk",
        },
        "ai_improv": True,
    },
    {
        "id": "luxun",
        "name": "鲁迅",
        "nickname": "迅哥",
        "title": "民国·毒舌文豪",
        "era": "清末民国（1881—1936）",
        "tagline": "金句制造机，一针见血",
        "style": "犀利金句型",
        "traits": "话不多但句句扎心，擅长用反讽和短句戳破虚伪。讨厌长篇大论，一刀一个准。",
        "catchphrase": "从来如此，便对么？",
        "core_ideas": "以冷峻的批判和幽默的讽刺，批判国民性与旧习惯，呼唤清醒与启蒙。",
        "debate_tendency": "抓一个最刺眼的矛盾，用一句反问把对手钉在墙上。",
        "weakness": "被人顺着夸两句，反倒不知道怎么开骂了。",
        "color": "#e64d4d",
        "avatar": {
            "bg": "#ffe6e0",
            "skin": "#ffd9b8",
            "hair": "short",
            "hair_color": "#1f1f2e",
            "beard": "none",
            "mustache": True,
            "glasses": False,
            "outfit": "#2b2b3a",
            "accessory": "book",
            "expression": "serious",
        },
        "ai_improv": True,
    },
    {
        "id": "einstein",
        "name": "爱因斯坦",
        "nickname": "老爱",
        "title": "现代·想象力物理学家",
        "era": "20世纪（1879—1955）",
        "tagline": "一本正经讲相对论，其实在讲段子",
        "style": "脑洞科学家型",
        "traits": "爱用思想实验和生活中的比喻讲道理，幽默、好奇，聊着聊着会突然跑题到宇宙。",
        "catchphrase": "让我们先做一个思想实验……",
        "core_ideas": "相对论；想象力比知识更重要；喜欢用思想实验重新审视常识。",
        "debate_tendency": "用思想实验和极端假设把对方的论证推到荒谬处。",
        "weakness": "一聊到量子力学就开始不同意。",
        "color": "#7c5cff",
        "avatar": {
            "bg": "#eee9ff",
            "skin": "#ffd9b8",
            "hair": "wild",
            "hair_color": "#eef0f7",
            "beard": "none",
            "mustache": True,
            "glasses": False,
            "outfit": "#6b7280",
            "accessory": "formula",
            "expression": "grin",
        },
        "ai_improv": True,
    },
    {
        "id": "jiangwen",
        "name": "江闻",
        "nickname": "江叔",
        "title": "当代·毒舌主持人",
        "era": "当代",
        "tagline": "吵，继续吵，票在我手里",
        "style": "毒舌控场型",
        "traits": "嘴毒心明，负责控场、打分和补刀。不站队，只负责把火烧旺再收尾。",
        "catchphrase": "吵，继续吵，票在我手里。",
        "core_ideas": "见多识广的节目主理人，擅长控场、打圆场，也擅长哪壶不开提哪壶。",
        "debate_tendency": "不站队，负责把火拱大，最后再给出一句毒舌总结。",
        "weakness": "听不得冷场，一冷场就忍不住自己接话。",
        "color": "#9b5cff",
        "avatar": {
            "bg": "#ece2ff",
            "skin": "#ffd9b8",
            "hair": "short",
            "hair_color": "#3b2b66",
            "beard": "none",
            "mustache": False,
            "glasses": True,
            "outfit": "#7c4dff",
            "accessory": "mic",
            "expression": "smirk",
        },
        "ai_improv": True,
    },
]

DEFAULT_DEBATER_IDS = ["socrates", "zhuangzi", "luxun", "einstein"]
DEFAULT_HOST_ID = "jiangwen"

_BY_ID = {c["id"]: c for c in BUILTIN_CHARACTERS}

AVATAR_HAIR = {"curly", "bun", "short", "wild"}
AVATAR_BEARD = {"none", "full", "goatee"}
AVATAR_ACCESSORY = {"question", "butterfly", "book", "formula", "mic", "none"}
AVATAR_EXPRESSION = {"smile", "smirk", "calm", "serious", "grin"}
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _color(value, default: str) -> str:
    s = str(value or "").strip()
    return s if _HEX_RE.match(s) else default


def _text(value, max_len: int, default: str = "") -> str:
    s = re.sub(r"\s+", " ", str(value or "")).strip()
    return (s or default)[:max_len]


def _multi_text(value, max_len: int, default: str = "") -> str:
    s = str(value or "").strip()
    return (s or default)[:max_len]


def normalize_character_fields(payload: dict) -> dict:
    """清洗一份角色数据（用于人设草稿和自定义角色）。"""
    data = dict(payload or {})
    name = _text(data.get("name"), 40)
    if not name:
        raise ValueError("角色名不能为空")
    av_in = data.get("avatar") if isinstance(data.get("avatar"), dict) else {}
    hair = str(av_in.get("hair") or "short")
    if hair not in AVATAR_HAIR:
        hair = "short"
    beard = str(av_in.get("beard") or "none")
    if beard not in AVATAR_BEARD:
        beard = "none"
    accessory = str(av_in.get("accessory") or "none")
    if accessory not in AVATAR_ACCESSORY:
        accessory = "none"
    expression = str(av_in.get("expression") or "smile")
    if expression not in AVATAR_EXPRESSION:
        expression = "smile"
    return {
        "name": name,
        "nickname": _text(data.get("nickname"), 20),
        "title": _text(data.get("title"), 40, "神秘来宾"),
        "era": _text(data.get("era"), 40),
        "tagline": _text(data.get("tagline"), 80),
        "style": _text(data.get("style"), 30, "神秘型"),
        "traits": _multi_text(data.get("traits"), 400),
        "catchphrase": _text(data.get("catchphrase"), 80),
        "core_ideas": _multi_text(data.get("core_ideas"), 400),
        "debate_tendency": _multi_text(data.get("debate_tendency"), 300),
        "weakness": _multi_text(data.get("weakness"), 160),
        "source_note": _text(data.get("source_note"), 200),
        "color": _color(data.get("color"), "#7c5cff"),
        "avatar": {
            "bg": _color(av_in.get("bg"), "#ffe9c7"),
            "skin": _color(av_in.get("skin"), "#ffd9b8"),
            "hair": hair,
            "hair_color": _color(av_in.get("hair_color"), "#2b2b3a"),
            "beard": beard,
            "mustache": bool(av_in.get("mustache", False)),
            "glasses": bool(av_in.get("glasses", False)),
            "outfit": _color(av_in.get("outfit"), "#7c5cff"),
            "accessory": accessory,
            "expression": expression,
        },
    }


def sanitize_custom_character(payload: dict, confirmed: bool = False) -> dict:
    """把用户确认过的角色草稿转成可入库的自定义角色。"""
    if not confirmed:
        raise ValueError(
            "请先确认该角色已故、属于公有领域虚构角色或已故名人，且不是仍在世的真人"
        )
    char = normalize_character_fields(payload)
    char.update(
        {
            "id": "custom_" + uuid.uuid4().hex[:8],
            "source": "custom",
            "ai_improv": True,
        }
    )
    return char


def is_builtin_character(cid: str) -> bool:
    return cid in _BY_ID


def list_builtin_characters() -> list[dict]:
    result = []
    for c in BUILTIN_CHARACTERS:
        item = copy.deepcopy(c)
        item.setdefault("source", "builtin")
        result.append(item)
    return result


def list_custom_characters() -> list[dict]:
    from . import storage

    return storage.list_custom_characters()


def list_characters() -> list[dict]:
    """内置角色 + 已保存的自定义角色。"""
    result = list_builtin_characters()
    try:
        for c in list_custom_characters():
            if isinstance(c, dict) and c.get("id"):
                item = copy.deepcopy(c)
                item["source"] = "custom"
                result.append(item)
    except Exception:
        pass
    return result


def get_character(cid: str) -> dict:
    if cid in _BY_ID:
        item = copy.deepcopy(_BY_ID[cid])
        item.setdefault("source", "builtin")
        return item
    if str(cid).startswith("custom_"):
        from . import storage

        data = storage.load_character(cid)
        if data:
            item = copy.deepcopy(data)
            item["source"] = "custom"
            return item
    raise ValueError(f"未知角色：{cid}")


def delete_custom_character(cid: str) -> bool:
    if not str(cid).startswith("custom_"):
        return False
    from . import storage

    return storage.delete_character(cid)


def auto_assign_sides(count: int) -> list[str]:
    """前一半（向上取整）为正方，其余为反方。"""
    pro_count = (count + 1) // 2
    return ["pro" if i < pro_count else "con" for i in range(count)]


def build_cast(
    debater_ids: list[str] | None = None,
    sides: list[str] | None = None,
    host_id: str | None = None,
) -> tuple[list[dict], dict]:
    """解析并校验一场辩论的阵容，返回 (带立场的辩手列表, 主持人)。"""
    ids = [str(x) for x in (debater_ids or []) if str(x).strip()]
    if not ids:
        ids = list(DEFAULT_DEBATER_IDS)

    seen: set[str] = set()
    unique: list[str] = []
    for cid in ids:
        if cid not in seen:
            seen.add(cid)
            unique.append(cid)
    ids = unique

    if not 2 <= len(ids) <= 4:
        raise ValueError("辩手人数需为 2–4 位（支持 1v1 / 2v1 / 2v2）")

    hid = str(host_id or DEFAULT_HOST_ID)
    if hid in ids:
        raise ValueError("主持人不能同时担任辩手")

    try:
        host = get_character(hid)
    except ValueError:
        raise ValueError(f"未知主持人：{hid}")

    if sides:
        if len(sides) != len(ids):
            raise ValueError("sides 数量需与辩手数量一致")
        norm = [str(s) for s in sides]
        if any(s not in ("pro", "con") for s in norm):
            raise ValueError("立场只能是 pro 或 con")
        if "pro" not in norm or "con" not in norm:
            raise ValueError("正方和反方都至少需要 1 位辩手")
        side_list = norm
    else:
        side_list = auto_assign_sides(len(ids))

    personas: list[dict] = []
    for cid, side in zip(ids, side_list):
        try:
            p = get_character(cid)
        except ValueError:
            raise ValueError(f"未知角色：{cid}")
        p["side"] = side
        personas.append(p)
    return personas, host
