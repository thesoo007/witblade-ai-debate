"""命令行跑一场辩论，用于验证编排逻辑与输出质量。

用法：
  python scripts/cli_debate.py            # 用 .env 里的真实 DeepSeek
  $env:MOCK='1'; python scripts/cli_debate.py   # 离线 mock
可选环境变量：ROUNDS（默认 1）、TOPIC（默认使用内置话题）
"""
from __future__ import annotations

import asyncio
import os
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config  # noqa: E402
from app.orchestrator import create_session  # noqa: E402


async def main() -> int:
    rounds = int(os.environ.get("ROUNDS", "1"))
    topic = os.environ.get("TOPIC", "豆腐脑该吃甜的还是咸的？")
    print(f"MOCK={config.MOCK}  MODEL={config.MODEL}  ROUNDS={rounds}")
    session = create_session(topic, rounds)
    await session.run()

    counts = Counter(e["type"] for e in session.events)
    print(f"stage={session.stage}  done={session.done}  turns={len(session.transcript)}")
    print(f"turns_out={len(session.transcript)}  claims={len(session.claims)}  attacks={len(session.attacks)}")
    print("event_counts:", dict(counts))

    print("\n===== 辩论记录 =====")
    for t in session.transcript:
        print(f"[{t['stage']}] {t['speaker_name']}（{t['side']}） claim={t['claim']}")
        print(f"    {t['argument']}")
        print(f"    rebuttal_to={t['rebuttal_to']}  one_liner={t['one_liner']}")

    print("\n===== 裁判 =====")
    print(session.verdict)

    errors = [e for e in session.events if e["type"] == "error"]
    if errors:
        print("\nERRORS:", errors)
        return 1

    # 导出文件
    out = Path(__file__).resolve().parent.parent / "exports"
    out.mkdir(exist_ok=True)
    md_path = out / f"cli_{session.session_id}.md"
    md_path.write_text(session.export_markdown(), encoding="utf-8")
    print(f"\nexported: {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
