"""通用工具：从模型输出里提取 JSON、增量提取字符串字段（用于流式展示）。"""
from __future__ import annotations

import json
import re


def extract_json_object(text: str) -> dict:
    """尽量宽容地从模型输出中解析出 JSON 对象。"""
    raw = (text or "").strip()
    if not raw:
        raise ValueError("模型输出为空")

    # 去掉 markdown 代码块包裹
    fenced = re.match(r"^```[a-zA-Z0-9_-]*\s*\n?(.*?)\n?```$", raw, re.S)
    if fenced:
        raw = fenced.group(1).strip()

    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass

    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = raw[start : end + 1]
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except Exception:
            fixed = re.sub(r",\s*([}\]])", r"\1", candidate)
            obj = json.loads(fixed)
            if isinstance(obj, dict):
                return obj
    raise ValueError("模型输出中没有找到合法 JSON 对象")


def extract_string_field_prefix(text: str, field: str) -> str:
    """从（可能还没收完的）JSON 文本里，取出某个字符串字段的当前前缀。

    用途：模型以 JSON 形式流式输出时，前端只想实时看到 argument 字段的文字，
    而不是一堆花括号和引号。
    """
    match = re.search(r'"' + re.escape(field) + r'"\s*:\s*"', text)
    if not match:
        return ""
    return _decode_json_string_prefix(text[match.end():])


def _decode_json_string_prefix(segment: str) -> str:
    out: list[str] = []
    i = 0
    n = len(segment)
    simple = {
        '"': '"',
        "\\": "\\",
        "/": "/",
        "b": "\b",
        "f": "\f",
        "n": "\n",
        "r": "\r",
        "t": "\t",
    }
    while i < n:
        ch = segment[i]
        if ch == '"':
            break
        if ch == "\\":
            if i + 1 >= n:
                break
            nxt = segment[i + 1]
            if nxt == "u":
                if i + 6 > n:
                    break
                hexs = segment[i + 2 : i + 6]
                if len(hexs) < 4 or any(c not in "0123456789abcdefABCDEF" for c in hexs):
                    break
                out.append(chr(int(hexs, 16)))
                i += 6
                continue
            if nxt in simple:
                out.append(simple[nxt])
                i += 2
                continue
            out.append(nxt)
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def char_bigrams(text: str) -> set[str]:
    """去掉标点和空白后的字符二元组，用于轻量相似度计算。"""
    cleaned = re.sub(r"[\s，。！？、；：,.!?;:\"'“”‘’（）()【】\[\]…—\-]+", "", text or "")
    if len(cleaned) < 2:
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + 2] for i in range(len(cleaned) - 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0
