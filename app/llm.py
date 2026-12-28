"""DeepSeek 客户端（OpenAI 兼容接口），支持流式与 JSON 输出。"""
from __future__ import annotations

from typing import AsyncIterator

import httpx

from . import config


class LLMError(RuntimeError):
    pass


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {config.API_KEY}",
        "Content-Type": "application/json",
    }


async def stream_json(
    messages: list[dict],
    *,
    temperature: float = 0.9,
    max_tokens: int = 900,
    timeout: float = 90.0,
) -> AsyncIterator[str]:
    """流式调用模型，逐块产出模型输出的文本（JSON 片段）。"""
    payload = {
        "model": config.MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
        "response_format": {"type": "json_object"},
    }
    url = f"{config.BASE_URL}/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout)) as client:
            async with client.stream(
                "POST", url, headers=_headers(), json=payload
            ) as resp:
                if resp.status_code != 200:
                    body = (await resp.aread()).decode("utf-8", "replace")
                    raise LLMError(f"DeepSeek API {resp.status_code}: {body[:400]}")
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        obj = __import__("json").loads(data)
                    except Exception:
                        continue
                    choices = obj.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    piece = delta.get("content") or ""
                    if piece:
                        yield piece
    except httpx.TimeoutException as exc:
        raise LLMError(f"请求超时：{exc}") from exc
    except httpx.HTTPError as exc:
        raise LLMError(f"网络错误：{exc}") from exc


async def chat_json(
    messages: list[dict],
    *,
    temperature: float = 0.8,
    max_tokens: int = 1200,
    timeout: float = 90.0,
) -> str:
    """非流式调用模型，返回 JSON 文本。"""
    payload = {
        "model": config.MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
        "response_format": {"type": "json_object"},
    }
    url = f"{config.BASE_URL}/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout)) as client:
            resp = await client.post(url, headers=_headers(), json=payload)
            if resp.status_code != 200:
                raise LLMError(
                    f"DeepSeek API {resp.status_code}: {resp.text[:400]}"
                )
            obj = resp.json()
            return obj["choices"][0]["message"]["content"]
    except (KeyError, IndexError, ValueError) as exc:
        raise LLMError(f"响应解析失败：{exc}") from exc
    except httpx.TimeoutException as exc:
        raise LLMError(f"请求超时：{exc}") from exc
    except httpx.HTTPError as exc:
        raise LLMError(f"网络错误：{exc}") from exc
