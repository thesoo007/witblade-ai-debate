"""批量评测：用固定题集跑多场辩论，输出 JSON + Markdown 指标报告。

用法：
  $env:MOCK='1'; python scripts/evaluate.py --runs 3 --rounds 1 --cast 2v1
  python scripts/evaluate.py --runs 2 --rounds 1 --cast 2v1
可选：
  --baseline 旧报告.json   与上一份评测做前后对比
  --topic "话题"           只跑一个指定话题
  --out exports/eval       报告输出目录
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config  # noqa: E402
from app.characters import build_cast  # noqa: E402
from app.evaluation import (  # noqa: E402
    aggregate_metrics,
    compare_summaries,
    compute_session_metrics,
    render_markdown_report,
)
from app.orchestrator import DebateSession  # noqa: E402
from app.personas import TOPICS  # noqa: E402

CASTS: dict[str, tuple[list[str], list[str]]] = {
    "2v2": (
        ["socrates", "zhuangzi", "luxun", "einstein"],
        ["pro", "pro", "con", "con"],
    ),
    "2v1": (
        ["socrates", "zhuangzi", "luxun"],
        ["pro", "pro", "con"],
    ),
    "1v1": (["socrates", "zhuangzi"], ["pro", "con"]),
}


async def run_eval(args) -> int:
    if args.mock:
        config.MOCK = True
    if not config.MOCK and not config.API_KEY:
        print("缺少 DEEPSEEK_API_KEY，无法跑真实评测；可加 --mock 离线跑通流程。")
        return 2

    debater_ids, sides = CASTS[args.cast]
    rows: list[dict] = []
    for i in range(args.runs):
        topic = args.topic or TOPICS[i % len(TOPICS)]
        personas, host = build_cast(
            debater_ids=debater_ids, sides=sides, host_id=args.host
        )
        session = DebateSession(
            session_id=f"eval_{int(time.time() * 1000)}_{i}",
            topic=topic,
            rounds=args.rounds,
            personas=personas,
            host=host,
            persist=False,
            quality_checks=not args.no_quality,
            semantic_check=args.semantic,
        )
        print(f"[{i + 1}/{args.runs}] {topic} ...", flush=True)
        await session.run()
        m = compute_session_metrics(session)
        rows.append(m)
        print(
            f"  completed={m['completed']} turns={m['turns']} "
            f"retries={m['retry_count']} errors={m['error_count']} "
            f"repetition_max={m['repetition']['max_similarity']} "
            f"attack_cov={m['attack_coverage']['claim_attack_coverage']} "
            f"avg_turn={m['latency']['avg_turn_seconds']}s "
            f"score_avg={m['score']['avg_total']} best={m['score']['best_name']} "
            f"struct={(m.get('argument_structure') or {}).get('completeness')} "
            f"rulings={(m.get('reasoning') or {}).get('clash_rulings')} "
            f"semantic={m['semantic']['checks']}/{m['semantic']['rejections']}",
            flush=True,
        )

    summary = aggregate_metrics(rows)
    compare_rows = None
    baseline_summary = None
    if args.baseline:
        try:
            baseline_data = json.loads(
                Path(args.baseline).read_text(encoding="utf-8")
            )
            baseline_summary = baseline_data.get("summary") or {}
            compare_rows = compare_summaries(baseline_summary, summary)
        except Exception as exc:
            print(f"基线读取失败：{exc}")

    meta = {
        "model": config.MODEL,
        "mock": config.MOCK,
        "runs": args.runs,
        "rounds": args.rounds,
        "cast": args.cast,
        "host": args.host,
        "quality_checks": not args.no_quality,
        "semantic_check": args.semantic,
        "topics": [r["topic"] for r in rows],
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    json_path = out_dir / f"eval_{stamp}.json"
    md_path = out_dir / f"eval_{stamp}.md"
    payload: dict = {"meta": meta, "summary": summary, "sessions": rows}
    if compare_rows is not None:
        payload["baseline"] = {
            "summary": baseline_summary,
            "delta": compare_rows,
        }
    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    md_path.write_text(
        render_markdown_report(rows, summary, meta, compare_rows), encoding="utf-8"
    )

    print("\n=== 汇总 ===")
    for key, value in summary.items():
        print(f"{key}: {value}")
    if compare_rows:
        print("\n=== 与基线对比 ===")
        for row in compare_rows:
            sign = "+" if row["delta"] > 0 else ""
            print(f"{row['label']}: {row['baseline']} -> {row['current']} ({sign}{row['delta']})")
    print(f"\nJSON: {json_path}")
    print(f"MD:   {md_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="辞锋 Witblade 批量评测")
    parser.add_argument("--runs", type=int, default=3, help="评测场次数")
    parser.add_argument("--rounds", type=int, default=1, help="每场自由辩论轮数")
    parser.add_argument("--cast", choices=sorted(CASTS), default="2v1", help="阵容")
    parser.add_argument("--host", default="jiangwen", help="主持人 id")
    parser.add_argument("--topic", default="", help="只跑指定话题")
    parser.add_argument("--mock", action="store_true", help="离线 mock 模式")
    parser.add_argument(
        "--no-quality", action="store_true", help="关闭启发式质量检测（用于 A/B 对比）"
    )
    parser.add_argument(
        "--semantic", action="store_true", help="开启 LLM 语义质检（每轮多一次调用）"
    )
    parser.add_argument("--baseline", default="", help="上一份评测 JSON，用于对比")
    parser.add_argument("--out", default="exports/eval", help="报告输出目录")
    args = parser.parse_args()
    return asyncio.run(run_eval(args))


if __name__ == "__main__":
    sys.exit(main())
