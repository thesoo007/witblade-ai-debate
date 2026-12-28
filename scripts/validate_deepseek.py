"""最小验证脚本：检查 .env 中的 DEEPSEEK_API_KEY 是否可用。

只打印状态与耗时，不打印密钥内容。
用法：python scripts/validate_deepseek.py
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ENV_PATH = BASE / ".env"


def load_env(path: Path) -> dict:
    data = {}
    if not path.exists():
        return data
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        data[k] = v
    return data


def post(url: str, key: str, payload: dict, timeout: int = 60):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    return urllib.request.urlopen(req, timeout=timeout)


def main() -> int:
    env = load_env(ENV_PATH)
    key = env.get("DEEPSEEK_API_KEY") or os.getenv("DEEPSEEK_API_KEY")
    if not key:
        print("FAIL  DEEPSEEK_API_KEY not found (.env missing or key empty)")
        return 2

    base = (env.get("DEEPSEEK_BASE_URL") or "https://api.deepseek.com").rstrip("/")
    model = env.get("DEEPSEEK_MODEL") or "deepseek-chat"
    url = f"{base}/chat/completions"

    print(f"key loaded: yes (length={len(key)})")
    print(f"base_url  : {base}")
    print(f"model     : {model}")

    # ---- 1) 非流式 + JSON 输出 ----
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "你是一个测试助手，只输出合法 JSON。"},
            {
                "role": "user",
                "content": '请只输出 JSON，不要其他文字：{"ok": true, "msg": "hello"}',
            },
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2,
        "max_tokens": 80,
        "stream": False,
    }
    t0 = time.time()
    try:
        with post(url, key, payload) as resp:
            raw = resp.read().decode("utf-8")
        dt = time.time() - t0
        data = json.loads(raw)
        content = data["choices"][0]["message"]["content"]
        try:
            json.loads(content)
            json_ok = True
        except Exception:
            json_ok = False
        print(f"PASS  json-mode  elapsed={dt:.2f}s  valid_json={json_ok}")
        print(f"      content_preview={content[:80]!r}")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        print(f"FAIL  json-mode  HTTP {e.code}: {body}")
        return 3
    except Exception as e:
        print(f"FAIL  json-mode  {type(e).__name__}: {e}")
        return 3

    # ---- 2) 流式 ----
    stream_payload = dict(payload)
    stream_payload["stream"] = True
    stream_payload["max_tokens"] = 60
    t0 = time.time()
    first_token_at = None
    chunks = 0
    acc = []
    try:
        with post(url, key, stream_payload) as resp:
            for raw_line in resp:
                line = raw_line.decode("utf-8", "replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                body = line[5:].strip()
                if body == "[DONE]":
                    break
                if first_token_at is None:
                    first_token_at = time.time() - t0
                try:
                    obj = json.loads(body)
                    delta = obj["choices"][0].get("delta", {})
                    piece = delta.get("content") or ""
                    if piece:
                        acc.append(piece)
                        chunks += 1
                except Exception:
                    continue
        total = time.time() - t0
        print(
            f"PASS  streaming  total={total:.2f}s  first_token={first_token_at:.2f}s  chunks={chunks}"
        )
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        print(f"FAIL  streaming  HTTP {e.code}: {body}")
        return 4
    except Exception as e:
        print(f"FAIL  streaming  {type(e).__name__}: {e}")
        return 4

    print("RESULT: DeepSeek API key is usable.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
