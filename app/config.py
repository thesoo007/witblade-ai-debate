"""运行配置：从 .env / 环境变量读取 DeepSeek 配置，不把密钥写进代码。"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"


def load_env(path: Path = ENV_PATH) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.exists():
        return data
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        data[key] = value
    return data


_ENV = load_env()


def _get(name: str, default: str = "") -> str:
    return os.environ.get(name) or _ENV.get(name) or default


def _flag(name: str) -> bool:
    return _get(name, "0").lower() in {"1", "true", "yes", "on"}


API_KEY = _get("DEEPSEEK_API_KEY")
BASE_URL = _get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = _get("DEEPSEEK_MODEL", "deepseek-chat")
MOCK = _flag("MOCK")
HOST_NAME = _get("HOST_NAME", "毒舌主持人")
DEFAULT_ROUNDS = int(_get("DEBATE_ROUNDS", "2"))


def ensure_key() -> None:
    if not MOCK and not API_KEY:
        raise RuntimeError(
            "缺少 DEEPSEEK_API_KEY：请在项目根目录的 .env 中配置，"
            "或设置同名环境变量（也可用 MOCK=1 离线演示）。"
        )
