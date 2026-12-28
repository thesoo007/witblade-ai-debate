"""辩论评测：从一场会话计算质量指标，并聚合多场结果、生成报告。"""
from __future__ import annotations

from statistics import mean
from typing import Any

from .utils import char_bigrams, jaccard

REPETITION_THRESHOLD = 0.72


def _round(value: float, digits: int = 3) -> float:
    try:
        return round(float(value), digits)
    except (TypeError, ValueError):
        return 0.0


def compute_session_metrics(session: Any) -> dict:
    """计算单场会话的评测指标（纯函数，不改动会话）。"""
    transcript = list(getattr(session, "transcript", []) or [])
    claims = list(getattr(session, "claims", []) or [])
    attacks = list(getattr(session, "attacks", []) or [])
    events = list(getattr(session, "events", []) or [])
    personas = {p.get("id"): p for p in (getattr(session, "personas", []) or [])}
    verdict = getattr(session, "verdict", None) or {}

    turns = len(transcript)
    retry_count = sum(1 for e in events if e.get("type") == "turn_reset")
    error_count = sum(1 for e in events if e.get("type") == "error")
    turn_starts = sum(1 for e in events if e.get("type") == "turn_start")

    # 立场一致性
    stance_ok = sum(
        1
        for t in transcript
        if personas.get(t.get("speaker"), {}).get("side") == t.get("side")
    )

    # 结构有效性：rebuttal_to 必须指向已存在的论点；自由辩论还必须指向对方论点
    claim_ids = {c.get("id") for c in claims}
    claim_by_id = {c.get("id"): c for c in claims}
    debate_turns = [t for t in transcript if t.get("stage") == "debate"]
    rebuttal_valid = 0
    for t in transcript:
        target = t.get("rebuttal_to")
        if t.get("stage") == "debate":
            target_claim = claim_by_id.get(target)
            if target_claim and target_claim.get("speaker") != t.get("speaker"):
                rebuttal_valid += 1
        else:
            if not target or target in claim_ids:
                rebuttal_valid += 1
    rebuttal_valid_rate = rebuttal_valid / turns if turns else 0.0
    debate_rebuttal_rate = (
        sum(
            1
            for t in debate_turns
            if claim_by_id.get(t.get("rebuttal_to"))
            and claim_by_id[t.get("rebuttal_to")].get("speaker") != t.get("speaker")
        )
        / len(debate_turns)
        if debate_turns
        else 0.0
    )

    # 复读：与历史轮的字符 2-gram Jaccard
    max_sims: list[float] = []
    near_dupes = 0
    for i, t in enumerate(transcript):
        if i == 0:
            max_sims.append(0.0)
            continue
        new_bg = char_bigrams(f"{t.get('claim', '')} {t.get('argument', '')}")
        sims = [
            jaccard(
                new_bg,
                char_bigrams(f"{p.get('claim', '')} {p.get('argument', '')}"),
            )
            for p in transcript[:i]
        ]
        mx = max(sims) if sims else 0.0
        max_sims.append(mx)
        if mx >= REPETITION_THRESHOLD:
            near_dupes += 1

    # 论点/反驳覆盖
    attacked_ids = {a.get("target_claim") for a in attacks}
    answered = sum(1 for a in attacks if a.get("answered"))
    attacked_claims = len(attacked_ids & claim_ids)
    attack_coverage = {
        "claims": len(claims),
        "attacks": len(attacks),
        "claims_attacked": attacked_claims,
        "claim_attack_coverage": _round(attacked_claims / len(claims) if claims else 0.0),
        "attacks_answered": answered,
        "attack_answered_rate": _round(answered / len(attacks) if attacks else 0.0),
    }

    # 耗时（事件时间戳）
    latency: list[float] = []
    first_token_latency: list[float] = []
    cur_start = None
    cur_first = None
    for e in events:
        typ = e.get("type")
        ts = e.get("ts")
        if typ == "turn_start":
            cur_start = ts
            cur_first = None
        elif typ == "turn_token" and cur_start is not None and cur_first is None:
            cur_first = ts
            first_token_latency.append(max(0.0, ts - cur_start))
        elif typ == "turn_done" and cur_start is not None:
            latency.append(max(0.0, ts - cur_start))
            cur_start = None
            cur_first = None
    timestamps = [e.get("ts") for e in events if isinstance(e.get("ts"), (int, float))]
    total_duration = max(timestamps) - min(timestamps) if len(timestamps) >= 2 else 0.0

    # 发言分布 / 内容长度
    turns_per_speaker: dict[str, int] = {}
    for t in transcript:
        name = t.get("speaker_name") or t.get("speaker") or "?"
        turns_per_speaker[name] = turns_per_speaker.get(name, 0) + 1
    arg_lens = [len(t.get("argument") or "") for t in transcript]
    claim_lens = [len(t.get("claim") or "") for t in transcript]

    # 裁判分数
    scores = verdict.get("scores") if isinstance(verdict, dict) else None
    totals = []
    if isinstance(scores, list):
        for row in scores:
            if isinstance(row, dict):
                try:
                    totals.append(float(row.get("total", 0)))
                except (TypeError, ValueError):
                    pass
    best_id = verdict.get("best_debater", "") if isinstance(verdict, dict) else ""
    best_name = (personas.get(best_id) or {}).get("name", best_id)
    score_stats = {
        "avg_total": _round(mean(totals), 2) if totals else 0.0,
        "spread": _round(max(totals) - min(totals), 2) if totals else 0.0,
        "best_debater": best_id,
        "best_name": best_name,
        "golden_lines": len(verdict.get("golden_lines", [])) if isinstance(verdict, dict) else 0,
    }

    return {
        "session_id": getattr(session, "session_id", ""),
        "topic": getattr(session, "topic", ""),
        "rounds": getattr(session, "rounds", 0),
        "debater_count": len(personas),
        "completed": bool(getattr(session, "done", False) and verdict),
        "turns": turns,
        "turn_starts": turn_starts,
        "retry_count": retry_count,
        "retry_rate": _round(retry_count / turns if turns else 0.0),
        "error_count": error_count,
        "stance_consistency": _round(stance_ok / turns if turns else 0.0),
        "rebuttal_valid_rate": _round(rebuttal_valid_rate),
        "debate_rebuttal_rate": _round(debate_rebuttal_rate),
        "attack_coverage": attack_coverage,
        "repetition": {
            "max_similarity": _round(max(max_sims)) if max_sims else 0.0,
            "avg_max_similarity": _round(mean(max_sims)) if max_sims else 0.0,
            "near_duplicate_turns": near_dupes,
            "near_duplicate_rate": _round(near_dupes / turns if turns else 0.0),
        },
        "latency": {
            "avg_turn_seconds": _round(mean(latency)) if latency else 0.0,
            "avg_first_token_seconds": _round(mean(first_token_latency)) if first_token_latency else 0.0,
            "total_seconds": _round(total_duration, 2),
        },
        "content": {
            "avg_argument_chars": _round(mean(arg_lens), 1) if arg_lens else 0.0,
            "avg_claim_chars": _round(mean(claim_lens), 1) if claim_lens else 0.0,
        },
        "turns_per_speaker": turns_per_speaker,
        "score": score_stats,
    }


def aggregate_metrics(rows: list[dict]) -> dict:
    """聚合多场指标（对每场指标取均值）。"""
    if not rows:
        return {"sessions": 0}

    def avg(getter) -> float:
        vals = []
        for r in rows:
            v = getter(r)
            if isinstance(v, (int, float)):
                vals.append(float(v))
        return _round(mean(vals)) if vals else 0.0

    completed = sum(1 for r in rows if r.get("completed"))
    return {
        "sessions": len(rows),
        "completed_sessions": completed,
        "completion_rate": _round(completed / len(rows)),
        "total_turns": sum(int(r.get("turns", 0)) for r in rows),
        "total_retries": sum(int(r.get("retry_count", 0)) for r in rows),
        "total_errors": sum(int(r.get("error_count", 0)) for r in rows),
        "avg_retry_rate": avg(lambda r: r.get("retry_rate", 0)),
        "avg_stance_consistency": avg(lambda r: r.get("stance_consistency", 0)),
        "avg_rebuttal_valid_rate": avg(lambda r: r.get("rebuttal_valid_rate", 0)),
        "avg_debate_rebuttal_rate": avg(lambda r: r.get("debate_rebuttal_rate", 0)),
        "avg_claim_attack_coverage": avg(
            lambda r: (r.get("attack_coverage") or {}).get("claim_attack_coverage", 0)
        ),
        "avg_attack_answered_rate": avg(
            lambda r: (r.get("attack_coverage") or {}).get("attack_answered_rate", 0)
        ),
        "avg_repetition_max": avg(
            lambda r: (r.get("repetition") or {}).get("max_similarity", 0)
        ),
        "avg_near_duplicate_rate": avg(
            lambda r: (r.get("repetition") or {}).get("near_duplicate_rate", 0)
        ),
        "avg_turn_seconds": avg(lambda r: (r.get("latency") or {}).get("avg_turn_seconds", 0)),
        "avg_first_token_seconds": avg(
            lambda r: (r.get("latency") or {}).get("avg_first_token_seconds", 0)
        ),
        "avg_total_seconds": avg(lambda r: (r.get("latency") or {}).get("total_seconds", 0)),
        "avg_score_total": avg(lambda r: (r.get("score") or {}).get("avg_total", 0)),
        "avg_score_spread": avg(lambda r: (r.get("score") or {}).get("spread", 0)),
        "avg_argument_chars": avg(lambda r: (r.get("content") or {}).get("avg_argument_chars", 0)),
        "avg_claim_chars": avg(lambda r: (r.get("content") or {}).get("avg_claim_chars", 0)),
    }


COMPARE_KEYS = [
    ("completion_rate", "完成率"),
    ("avg_retry_rate", "重试率"),
    ("avg_stance_consistency", "立场一致率"),
    ("avg_rebuttal_valid_rate", "结构有效率"),
    ("avg_claim_attack_coverage", "论点被攻击覆盖率"),
    ("avg_attack_answered_rate", "攻击被回应率"),
    ("avg_repetition_max", "复读最大相似度"),
    ("avg_near_duplicate_rate", "近似复读轮次率"),
    ("avg_turn_seconds", "平均每轮耗时(s)"),
    ("avg_score_total", "裁判平均总分"),
    ("avg_score_spread", "裁判分差"),
]


def compare_summaries(baseline: dict, current: dict) -> list[dict]:
    rows = []
    for key, label in COMPARE_KEYS:
        b = baseline.get(key)
        c = current.get(key)
        if isinstance(b, (int, float)) and isinstance(c, (int, float)):
            rows.append(
                {
                    "key": key,
                    "label": label,
                    "baseline": _round(b),
                    "current": _round(c),
                    "delta": _round(c - b),
                }
            )
    return rows


def render_markdown_report(
    rows: list[dict],
    summary: dict,
    meta: dict,
    compare_rows: list[dict] | None = None,
) -> str:
    mode = "离线 mock" if meta.get("mock") else "真实 API"
    lines = [
        "# 辞锋 Witblade 辩论评测报告",
        "",
        f"- 生成时间：{meta.get('generated_at', '')}",
        f"- 模型：`{meta.get('model', '')}`（{mode}）",
        f"- 场次：{meta.get('runs')} 场；每场 {meta.get('rounds')} 轮自由辩论；阵容 {meta.get('cast')}；主持人 {meta.get('host')}",
        "",
        "## 汇总指标",
        "",
        "| 指标 | 值 | 说明 |",
        "|---|---|---|",
        f"| 完成率 | {summary.get('completion_rate')} | 完整跑完并产出裁判结果的场次占比 |",
        f"| 总轮次 | {summary.get('total_turns')} | 所有场次的发言轮数 |",
        f"| 自动重试次数 | {summary.get('total_retries')} | 质量检测触发重生成的次数 |",
        f"| 重试率 | {summary.get('avg_retry_rate')} | 重试次数 / 发言轮数 |",
        f"| 立场一致率 | {summary.get('avg_stance_consistency')} | 发言立场与分配立场一致的比例 |",
        f"| 结构有效率 | {summary.get('avg_rebuttal_valid_rate')} | rebuttal_to 合法且非自攻的比例 |",
        f"| 论点被攻击覆盖率 | {summary.get('avg_claim_attack_coverage')} | 至少被反驳过一次的论点占比 |",
        f"| 攻击被回应率 | {summary.get('avg_attack_answered_rate')} | 被反驳后得到回应的攻击占比 |",
        f"| 复读最大相似度（均值） | {summary.get('avg_repetition_max')} | 每场最高 2-gram Jaccard 的均值（阈值 0.72） |",
        f"| 近似复读轮次率 | {summary.get('avg_near_duplicate_rate')} | 超过阈值的近似复读轮次占比 |",
        f"| 平均每轮耗时 | {summary.get('avg_turn_seconds')} s | 从 turn_start 到 turn_done |",
        f"| 平均首 token 延迟 | {summary.get('avg_first_token_seconds')} s | 从 turn_start 到首个 turn_token |",
        f"| 裁判平均总分 | {summary.get('avg_score_total')} | 每场平均总分 |",
        f"| 裁判分差 | {summary.get('avg_score_spread')} | 每场最高分与最低分之差 |",
        "",
        "## 分场结果",
        "",
        "| 场次 | 话题 | 完成 | 轮次 | 重试 | 立场一致 | 结构有效 | 论点覆盖 | 复读最大 | 均轮耗时 | 平均分 | 最佳辩手 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(rows, 1):
        best = (r.get("score") or {}).get("best_name") or (r.get("score") or {}).get("best_debater", "")
        lines.append(
            f"| {i} | {r.get('topic', '')} | {'是' if r.get('completed') else '否'} | "
            f"{r.get('turns')} | {r.get('retry_count')} | {r.get('stance_consistency')} | "
            f"{r.get('rebuttal_valid_rate')} | "
            f"{(r.get('attack_coverage') or {}).get('claim_attack_coverage')} | "
            f"{(r.get('repetition') or {}).get('max_similarity')} | "
            f"{(r.get('latency') or {}).get('avg_turn_seconds')}s | "
            f"{(r.get('score') or {}).get('avg_total')} | {best} |"
        )
    if compare_rows:
        lines += [
            "",
            "## 与基线对比",
            "",
            "| 指标 | 基线 | 当前 | 变化 |",
            "|---|---|---|---|",
        ]
        for row in compare_rows:
            delta = row["delta"]
            sign = "+" if delta > 0 else ""
            lines.append(
                f"| {row['label']} | {row['baseline']} | {row['current']} | {sign}{delta} |"
            )
    lines += [
        "",
        "## 指标说明",
        "",
        "- 复读相似度使用字符 2-gram Jaccard（与运行时质量检测一致），阈值 0.72；",
        "- 结构有效率统计每轮发言的 rebuttal_to 是否指向已存在的论点（自由辩论还要求指向对方论点）；",
        "- 论点被攻击覆盖率 = 至少被反驳过一次的论点 / 全部论点；",
        "- 攻击被回应率 = 已被回应的攻击 / 全部攻击；",
        "- 耗时来自事件流时间戳，真实 API 模式下包含模型与网络延迟；",
        "- 本评测仅用于观察系统质量，不评价观点对错；角色内容均为 AI 演绎。",
        "",
        "> 运行命令：`python scripts/evaluate.py --runs 3 --rounds 1 --cast 2v1`",
    ]
    return "\n".join(lines)
