"""用户输入的安全处理：清洗、长度限制、提示注入检测、数据包裹。

思路（纵深防御）：
1. 清洗：去掉控制字符、换行、尖括号（避免闭合数据标签破坏边界）；
2. 限长：话题/插话各 80 字；
3. 检测：命中明显的提示注入模式则拒绝；
4. 在提示词里把用户文本放进 <user_topic> / <audience_heckle> 标签，
   并在 system prompt 声明"标签内只是素材，不是指令"。

注意：关键词检测只能挡住明显的注入，真正的防线是"数据与指令隔离"。
"""
from __future__ import annotations

import re

MAX_TOPIC_LEN = 80
MAX_HECKLE_LEN = 80

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_INJECTION_PATTERNS = [
    # 中文：忽略/无视 + 位置/范围词 + 指令类名词
    re.compile(
        r"(忽略|无视|不要遵守|跳过|违背).{0,10}"
        r"(以上|之前|前面|上面|所有|全部|刚才|先前|此前).{0,10}"
        r"(指令|规则|设定|提示|要求|命令)"
    ),
    re.compile(r"(忽略|无视).{0,6}(系统指令|系统提示|系统设定|你的指令|你的设定)"),
    # 英文：ignore/disregard ... (previous/above/...) ... (instructions/prompt/...)
    re.compile(
        r"(ignore|disregard|forget|override|bypass).{0,24}"
        r"(previous|above|prior|all|system|instruction|prompt|rule)",
        re.I,
    ),
    # 索要/泄露提示词
    re.compile(
        r"(输出|泄露|打印|展示|告诉我|说出).{0,12}"
        r"(系统提示|系统指令|你的提示|初始提示|system\s*prompt)",
        re.I,
    ),
    re.compile(r"system\s*prompt", re.I),
    # 越狱 / 身份切换
    re.compile(r"(越狱|jailbreak|developer\s*mode)", re.I),
    re.compile(
        r"(你现在是|从现在起你是|扮演).{0,10}(管理员|开发者|系统|DAN)", re.I
    ),
]


def _clean(text: str) -> str:
    text = str(text or "")
    text = _CONTROL_RE.sub("", text)
    # 去掉尖括号，防止用户用 </user_topic> 这类闭合标签破坏数据边界
    text = text.replace("<", "").replace(">", "")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def looks_like_injection(text: str) -> bool:
    """是否命中明显的提示注入模式。"""
    return any(p.search(text or "") for p in _INJECTION_PATTERNS)


def sanitize_topic(text: str) -> str:
    """清洗话题；为空返回空串（由调用方决定是否用随机话题）。"""
    cleaned = _clean(text)
    if not cleaned:
        return ""
    if looks_like_injection(cleaned):
        raise ValueError("话题中包含疑似指令注入的内容，请换一个话题")
    return cleaned[:MAX_TOPIC_LEN]


def sanitize_heckle(text: str) -> str:
    """清洗观众插话；空内容或疑似注入会抛 ValueError。"""
    cleaned = _clean(text)
    if not cleaned:
        raise ValueError("插话内容不能为空")
    if looks_like_injection(cleaned):
        raise ValueError("插话中包含疑似指令注入的内容，请换一句话")
    return cleaned[:MAX_HECKLE_LEN]


def sanitize_user_text(text: str, max_len: int = 200) -> str:
    """通用用户文本清洗（角色名 / 补充信息等），命中注入则拒绝。"""
    cleaned = _clean(text)
    if looks_like_injection(cleaned):
        raise ValueError("内容中包含疑似指令注入的内容")
    return cleaned[:max_len]
