"""辩论编排器：多智能体调度、论点账本、质量检测、SSE 事件广播。"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Optional

from . import config, llm, mock, storage
from .characters import build_cast
from .models import ATTACK_TYPE_CN, WINNER_CN, TurnOut, VerdictOut
from .prompts import (
    SIDE_CN,
    STAGE_CN,
    build_host_comment_messages,
    build_judge_messages,
    build_turn_messages,
)
from .quality import check_turn_quality
from .security import sanitize_heckle
from .utils import (
    char_bigrams,
    extract_json_object,
    extract_string_field_prefix,
    jaccard,
)

logger = logging.getLogger(__name__)

REPETITION_THRESHOLD = 0.72
MAX_ATTEMPTS = 3

# 运行中的会话（内存存储，演示够用）
SESSIONS: dict[str, "DebateSession"] = {}


@dataclass
class DebateSession:
    session_id: str
    topic: str
    rounds: int
    personas: list[dict]
    created_at: float = field(default_factory=time.time)
    host: dict = field(default_factory=dict)
    persist: bool = True
    quality_checks: bool = True
    semantic_check: bool = False
    semantic_checks: int = 0
    semantic_rejections: int = 0
    semantic_issues: dict[str, int] = field(default_factory=dict)
    host_comments: list[dict] = field(default_factory=list)
    pending_heckle: str = ""
    claims: list[dict] = field(default_factory=list)
    attacks: list[dict] = field(default_factory=list)
    transcript: list[dict] = field(default_factory=list)
    votes: dict[str, int] = field(default_factory=lambda: {"pro": 0, "con": 0, "laugh": 0})
    heckles: list[str] = field(default_factory=list)
    verdict: Optional[dict] = None
    events: list[dict] = field(default_factory=list)
    subscribers: set = field(default_factory=set)
    started: bool = False
    done: bool = False
    stage: str = "waiting"
    last_speaker: Optional[str] = None
    task: Optional[asyncio.Task] = None

    # ------------------------------------------------------------------ 事件
    def emit(self, event: dict) -> None:
        event = dict(event)
        event.setdefault("index", len(self.events))
        event.setdefault("ts", time.time())
        self.events.append(event)
        for queue in list(self.subscribers):
            try:
                queue.put_nowait(event)
            except Exception:
                pass
        if event.get("type") in {
            "turn_done",
            "verdict",
            "done",
            "error",
            "vote_update",
            "heckle_new",
            "host_comment",
        }:
            self._persist()

    def _persist(self) -> None:
        if not self.persist:
            return
        try:
            storage.save_session(
                session_id=self.session_id,
                topic=self.topic,
                rounds=self.rounds,
                snapshot=self.snapshot(),
                events=self.events,
                created_at=self.created_at,
            )
        except Exception:
            logger.exception("会话持久化失败")

    @classmethod
    def from_snapshot(
        cls, snapshot: dict, events: list[dict] | None = None
    ) -> "DebateSession":
        """从持久化的快照重建会话（用于历史查看 / 回放）。"""
        session = cls(
            session_id=str(snapshot.get("session_id", "")),
            topic=str(snapshot.get("topic", "")),
            rounds=int(snapshot.get("rounds", 2)),
            personas=list(snapshot.get("personas") or []),
            created_at=float(snapshot.get("created_at", time.time())),
        )
        session.host = dict(snapshot.get("host") or {})
        session.quality_checks = bool(snapshot.get("quality_checks", True))
        session.semantic_check = bool(snapshot.get("semantic_check", False))
        session.semantic_checks = int(snapshot.get("semantic_checks", 0) or 0)
        session.semantic_rejections = int(snapshot.get("semantic_rejections", 0) or 0)
        session.semantic_issues = dict(snapshot.get("semantic_issues") or {})
        session.claims = list(snapshot.get("claims") or [])
        session.attacks = list(snapshot.get("attacks") or [])
        session.transcript = list(snapshot.get("transcript") or [])
        session.votes = dict(
            snapshot.get("votes") or {"pro": 0, "con": 0, "laugh": 0}
        )
        session.heckles = list(snapshot.get("heckles") or [])
        session.host_comments = list(snapshot.get("host_comments") or [])
        session.verdict = snapshot.get("verdict")
        session.stage = str(snapshot.get("stage", "done"))
        session.done = bool(snapshot.get("done", True))
        session.events = list(events or [])
        session.started = True
        return session

    def ensure_started(self) -> None:
        if self.task is None:
            self.task = asyncio.create_task(self.run())

    async def subscribe(self):
        queue: asyncio.Queue = asyncio.Queue()
        start_index = len(self.events)
        self.subscribers.add(queue)
        try:
            done_replayed = False
            for event in self.events[:start_index]:
                yield event
                if event.get("type") == "done":
                    done_replayed = True
            if done_replayed:
                return
            self.ensure_started()
            while True:
                event = await queue.get()
                yield event
                if event.get("type") == "done":
                    return
        finally:
            self.subscribers.discard(queue)

    # ------------------------------------------------------------------ 互动
    def add_vote(self, choice: str) -> dict:
        if choice not in self.votes:
            raise ValueError("投票选项只能是 pro / con / laugh")
        self.votes[choice] += 1
        self.emit({"type": "vote_update", "votes": dict(self.votes)})
        return dict(self.votes)

    def add_heckle(self, text: str) -> None:
        text = sanitize_heckle(text)
        self.heckles.append(text)
        self.pending_heckle = text
        self.emit({"type": "heckle_new", "text": text})

    # ------------------------------------------------------------------ 快照
    def snapshot(self) -> dict:
        return {
            "session_id": self.session_id,
            "topic": self.topic,
            "rounds": self.rounds,
            "created_at": self.created_at,
            "stage": self.stage,
            "done": self.done,
            "personas": self.personas,
            "host": self.host,
            "quality_checks": self.quality_checks,
            "semantic_check": self.semantic_check,
            "semantic_checks": self.semantic_checks,
            "semantic_rejections": self.semantic_rejections,
            "semantic_issues": self.semantic_issues,
            "transcript": self.transcript,
            "claims": self.claims,
            "attacks": self.attacks,
            "votes": self.votes,
            "heckles": self.heckles,
            "host_comments": self.host_comments,
            "verdict": self.verdict,
        }

    # ------------------------------------------------------------------ 文本
    def _ledger_text(self) -> str:
        if not self.claims:
            return ""
        lines = []
        for claim in self.claims:
            related = [a for a in self.attacks if a["target_claim"] == claim["id"]]
            if any(not a["answered"] for a in related):
                status = "被攻击·待回应"
            elif related:
                status = "已被回应"
            else:
                status = "未被攻击"
            line = (
                f"{claim['id']} | {claim['speaker_name']} | "
                f"{SIDE_CN[claim['side']]} | {claim['text']} | {status}"
            )
            details = []
            for field, label in (
                ("evidence", "论据"),
                ("warrant", "推理"),
                ("impact", "影响"),
            ):
                value = str(claim.get(field) or "").strip()
                if value:
                    details.append(f"{label}：{value}")
            if details:
                line += " | " + "；".join(details)
            lines.append(line)
        return "\n".join(lines)

    def _clash_text(self) -> str:
        """交锋列表：给裁判的焦点裁决提供稳定 id 与双方论点信息。"""
        if not self.attacks:
            return ""
        claim_by_id = {c["id"]: c for c in self.claims}
        lines = []
        for attack in self.attacks:
            target = claim_by_id.get(attack.get("target_claim")) or {}
            source = claim_by_id.get(attack.get("source_claim")) or {}
            type_cn = ATTACK_TYPE_CN.get(attack.get("attack_type") or "", "未标注")
            state = "已回应" if attack.get("answered") else "未回应"
            lines.append(
                f"{attack.get('id', '?')} | {attack.get('from_name', '?')} → "
                f"{target.get('speaker_name', '?')} | "
                f"攻击方论点 {attack.get('source_claim', '?')}"
                f"「{source.get('text', '')}」 | "
                f"目标论点 {attack.get('target_claim', '?')}"
                f"「{target.get('text', '')}」 | {type_cn} | {state}"
            )
        return "\n".join(lines)

    def _recent_text(self, n: int = 6) -> str:
        recent = self.transcript[-n:]
        return "\n".join(
            f"[{STAGE_CN.get(t['stage'], t['stage'])}] {t['speaker_name']}"
            f"（{SIDE_CN[t['side']]}）：{t['argument']}"
            for t in recent
        )

    def _pending_text(self, persona_id: str) -> str:
        """列出该辩手尚未回应的攻击（来自账本）。"""
        claim_by_id = {c["id"]: c for c in self.claims}
        lines = []
        for attack in self.attacks:
            if attack.get("answered"):
                continue
            if attack.get("target_speaker") != persona_id:
                continue
            src = claim_by_id.get(attack.get("source_claim"))
            if not src:
                continue
            tgt = claim_by_id.get(attack.get("target_claim"))
            target_text = tgt.get("text", "") if tgt else ""
            lines.append(
                f"- 攻击者 {src.get('speaker_name', '?')} 的论点 {src.get('id')}："
                f"「{src.get('text', '')}」——反驳的是你的论点 {attack.get('target_claim')}"
                f"「{target_text}」。回应时把 rebuttal_to 填 {src.get('id')}"
            )
            if len(lines) >= 3:
                break
        return "\n".join(lines)

    def _transcript_text(self) -> str:
        lines = []
        for t in self.transcript:
            line = (
                f"[{STAGE_CN.get(t['stage'], t['stage'])}] {t['speaker_name']}"
                f"（{SIDE_CN[t['side']]}）｜论点 {t.get('claim_id', '?')}："
                f"{t.get('claim', '')}｜发言：{t.get('argument', '')}"
            )
            details = []
            if t.get("attack_type"):
                type_cn = ATTACK_TYPE_CN.get(t["attack_type"], t["attack_type"])
                details.append(f"攻击类型：{type_cn}")
            for field, label in (
                ("evidence", "论据"),
                ("warrant", "推理"),
                ("impact", "影响"),
            ):
                value = str(t.get(field) or "").strip()
                if value:
                    details.append(f"{label}：{value}")
            if t.get("rebuttal_to"):
                details.append(f"rebuttal_to：{t['rebuttal_to']}")
            if t.get("one_liner"):
                details.append(f"金句：{t['one_liner']}")
            if details:
                line += "｜" + "；".join(details)
            lines.append(line)
        return "\n".join(lines)

    # ------------------------------------------------------------------ 调度
    def _pending_by_debater(self) -> dict[str, list[str]]:
        pending: dict[str, list[str]] = {}
        for attack in self.attacks:
            if attack["answered"]:
                continue
            pending.setdefault(attack["target_speaker"], []).append(attack["source_claim"])
        return pending

    def _pick_next_speaker(
        self, round_counts: dict[str, int], last_speaker: Optional[str]
    ) -> str:
        """每轮每位辩手只发一次言；轮内顺序按"谁被反驳谁先回应"动态决定。"""
        ids = [p["id"] for p in self.personas]
        eligible = [d for d in ids if round_counts.get(d, 0) == 0]
        pending = self._pending_by_debater()
        candidates = [d for d in eligible if pending.get(d)]
        if candidates:
            candidates.sort(key=lambda d: (-len(pending[d]), ids.index(d)))
        else:
            candidates = eligible
        if last_speaker in candidates and len(candidates) > 1:
            candidates.remove(last_speaker)
        return candidates[0]

    # ------------------------------------------------------------------ 校验
    def _validate_turn(self, turn: TurnOut, persona: dict, stage: str) -> Optional[str]:
        if not self.quality_checks:
            return None
        if turn.stance != persona["side"]:
            return f"立场错误：你必须站在{SIDE_CN[persona['side']]}立场"
        if turn.stage != stage:
            return f"stage 应为 {stage}"
        missing_parts = [
            label
            for field, label in (
                ("evidence", "evidence（论据）"),
                ("warrant", "warrant（推理）"),
                ("impact", "impact（影响）"),
            )
            if not str(getattr(turn, field) or "").strip()
        ]
        if missing_parts:
            return (
                "论证结构不完整："
                + "、".join(missing_parts)
                + " 不能为空；请分别写清具体依据、推理过程和这个论点为什么重要"
            )
        if stage == "debate" and not turn.attack_type:
            return (
                "自由辩论阶段必须在 attack_type 里选一种攻击类型："
                + " / ".join(ATTACK_TYPE_CN)
            )
        if stage != "debate" and turn.attack_type:
            return "attack_type 只在自由辩论阶段使用，开篇立论和结辩请填 null"
        claim_ids = {c["id"] for c in self.claims}
        if turn.rebuttal_to and turn.rebuttal_to not in claim_ids:
            return f"rebuttal_to={turn.rebuttal_to} 不在论点账本里，请从账本中选真实存在的 id"
        if stage == "debate":
            if not turn.rebuttal_to:
                return "自由辩论阶段必须把 rebuttal_to 填成论点账本里的一个具体论点 id"
            target = next(c for c in self.claims if c["id"] == turn.rebuttal_to)
            if target["speaker"] == persona["id"]:
                return "不能攻击自己上一轮的论点，请回应对方的论点"
        if stage == "closing" and not config.MOCK:
            pending_ids = {
                a.get("source_claim")
                for a in self.attacks
                if not a.get("answered") and a.get("target_speaker") == persona["id"]
            }
            if pending_ids and turn.rebuttal_to not in pending_ids:
                return "你的结辩里必须先回应一条还没回应的攻击，把攻击者的论点 id 填进 rebuttal_to"
        if not config.MOCK:
            new_bigrams = char_bigrams(turn.claim + " " + turn.argument)
            for prev in self.transcript:
                old_bigrams = char_bigrams(prev["claim"] + " " + prev["argument"])
                if jaccard(new_bigrams, old_bigrams) >= REPETITION_THRESHOLD:
                    return "这段论述和之前某轮太像了，请换一个新的论点角度"
        return None

    # ------------------------------------------------------------------ 生成
    async def _stream_turn(self, messages: list[dict], persona: dict, stage: str):
        if config.MOCK:
            variant = sum(
                1 for t in self.transcript if t["speaker"] == persona["id"]
            )
            text = mock.mock_turn_text(
                stage, persona, self.topic, self.claims,
                len(self.transcript) + 1, variant,
            )
            for i in range(0, len(text), 8):
                await asyncio.sleep(0.005)
                yield text[i : i + 8]
            return
        async for chunk in llm.stream_json(messages, max_tokens=1200):
            yield chunk

    async def _generate_turn(self, persona: dict, stage: str) -> TurnOut:
        last_error: Optional[str] = None
        semantic_failures = 0
        ledger_text = self._ledger_text()
        recent_text = self._recent_text()
        pending_text = self._pending_text(persona["id"])
        required_heckle = self.pending_heckle
        for attempt in range(MAX_ATTEMPTS):
            if attempt > 0:
                self.emit({"type": "turn_reset"})
            messages = build_turn_messages(
                persona=persona,
                topic=self.topic,
                stage=stage,
                ledger_text=ledger_text,
                recent_text=recent_text,
                votes=dict(self.votes),
                heckles=list(self.heckles),
                prev_error=last_error,
                pending_text=pending_text,
                required_heckle=required_heckle,
            )
            raw_parts: list[str] = []
            sent = 0
            try:
                async for piece in self._stream_turn(messages, persona, stage):
                    raw_parts.append(piece)
                    raw = "".join(raw_parts)
                    prefix = extract_string_field_prefix(raw, "argument")
                    if len(prefix) > sent:
                        self.emit({"type": "turn_token", "text": prefix[sent:]})
                        sent = len(prefix)
                raw = "".join(raw_parts)
                turn = TurnOut.model_validate(extract_json_object(raw))
                error = self._validate_turn(turn, persona, stage)
                if error:
                    last_error = error
                    continue
                if self.semantic_check:
                    result = await check_turn_quality(
                        persona,
                        self.topic,
                        turn.model_dump(),
                        recent_text=recent_text,
                        ledger_text=ledger_text,
                    )
                    self.semantic_checks += 1
                    if not result.get("passed", True):
                        self.semantic_rejections += 1
                        semantic_failures += 1
                        for issue in (result.get("issues") or ["unknown"]):
                            key = str(issue)
                            self.semantic_issues[key] = (
                                self.semantic_issues.get(key, 0) + 1
                            )
                        issues = "、".join(result.get("issues") or []) or "未通过"
                        reason = result.get("reason") or ""
                        last_error = f"语义质检未通过（{issues}）" + (
                            f"：{reason}" if reason else ""
                        )
                        if semantic_failures >= 2:
                            # 语义质检是软约束：重试一次后接受，避免整场辩论失败
                            return turn
                        continue
                return turn
            except Exception as exc:  # 网络错误 / JSON 校验失败 / 解析失败
                last_error = f"{type(exc).__name__}: {exc}"
                continue
        raise RuntimeError(f"辩手「{persona['name']}」发言生成失败：{last_error}")

    def _record_turn(self, persona: dict, turn: TurnOut) -> dict:
        claim_id = f"c{len(self.claims) + 1}"
        claim = {
            "id": claim_id,
            "speaker": persona["id"],
            "speaker_name": persona["name"],
            "side": persona["side"],
            "text": turn.claim,
            "argument": turn.argument,
            "evidence": turn.evidence,
            "warrant": turn.warrant,
            "impact": turn.impact,
            "attack_type": turn.attack_type,
        }
        self.claims.append(claim)

        if turn.rebuttal_to:
            # 本轮是在回应"攻击过我方论点"的某个新论点 → 标记该攻击已被回应
            for attack in self.attacks:
                if (
                    not attack["answered"]
                    and attack["source_claim"] == turn.rebuttal_to
                    and attack["target_speaker"] == persona["id"]
                ):
                    attack["answered"] = True

            # 本轮发起的新攻击（结辩不产生新攻击，避免制造无法回应的攻击）
            if turn.stage != "closing":
                target = next((c for c in self.claims if c["id"] == turn.rebuttal_to), None)
                if target and target["speaker"] != persona["id"]:
                    self.attacks.append(
                        {
                            "id": f"a{len(self.attacks) + 1}",
                            "from": persona["id"],
                            "from_name": persona["name"],
                            "target_claim": target["id"],
                            "target_speaker": target["speaker"],
                            "source_claim": claim_id,
                            "answered": False,
                            "attack_type": turn.attack_type or "",
                        }
                    )
        return claim

    async def _run_turn(self, persona: dict, stage: str) -> dict:
        self.emit(
            {
                "type": "turn_start",
                "stage": stage,
                "speaker": persona["id"],
                "name": persona["name"],
                "side": persona["side"],
                "color": persona.get("color", "#ffffff"),
            }
        )
        required_heckle = self.pending_heckle
        turn = await self._generate_turn(persona, stage)
        if required_heckle and self.pending_heckle == required_heckle:
            self.pending_heckle = ""
            self.emit({"type": "heckle_answered", "text": required_heckle})
        claim = self._record_turn(persona, turn)
        entry = {
            "turn_no": len(self.transcript) + 1,
            "claim_id": claim["id"],
            "speaker": persona["id"],
            "speaker_name": persona["name"],
            "side": persona["side"],
            "color": persona.get("color", "#ffffff"),
            "stage": stage,
            "claim": turn.claim,
            "evidence": turn.evidence,
            "warrant": turn.warrant,
            "impact": turn.impact,
            "attack_type": turn.attack_type,
            "argument": turn.argument,
            "rebuttal_to": turn.rebuttal_to,
            "one_liner": turn.one_liner,
            "confidence": turn.confidence,
        }
        self.transcript.append(entry)
        self.emit({"type": "turn_done", "turn": entry})
        return entry

    # ------------------------------------------------------------------ 各阶段
    async def _opening(self) -> None:
        self.stage = "opening"
        self.emit({"type": "stage", "stage": "opening", "label": STAGE_CN["opening"]})
        for persona in self.personas:
            await self._run_turn(persona, "opening")
            self.last_speaker = persona["id"]

    async def _free_debate(self) -> None:
        self.stage = "debate"
        for round_no in range(1, self.rounds + 1):
            self.emit(
                {
                    "type": "stage",
                    "stage": "debate",
                    "label": f"{STAGE_CN['debate']} 第{round_no}轮",
                    "round": round_no,
                }
            )
            round_counts = {p["id"]: 0 for p in self.personas}
            for _ in range(len(self.personas)):
                speaker_id = self._pick_next_speaker(round_counts, self.last_speaker)
                persona = next(p for p in self.personas if p["id"] == speaker_id)
                await self._run_turn(persona, "debate")
                round_counts[speaker_id] += 1
                self.last_speaker = speaker_id
            await self._host_comment(round_no)

    async def _host_comment(self, round_no: int) -> None:
        """主持人半场点评：失败时跳过，不影响辩论。"""
        comment = ""
        try:
            if config.MOCK:
                raw = mock.mock_host_comment(round_no, self.topic, self.personas)
            else:
                messages = build_host_comment_messages(
                    host=self.host,
                    topic=self.topic,
                    round_no=round_no,
                    transcript_text=self._transcript_text(),
                    ledger_text=self._ledger_text(),
                    votes=dict(self.votes),
                    clashes_text=self._clash_text(),
                )
                raw = await llm.chat_json(messages, temperature=0.8, max_tokens=220)
            data = extract_json_object(raw)
            comment = str(data.get("comment") or "").strip()
        except Exception:
            return
        if not comment:
            return
        self.host_comments.append({"round": round_no, "comment": comment})
        self.emit(
            {
                "type": "host_comment",
                "round": round_no,
                "text": comment,
                "host": self.host.get("id", ""),
                "host_name": self.host.get("name", ""),
            }
        )

    async def _closing(self) -> None:
        self.stage = "closing"
        self.emit({"type": "stage", "stage": "closing", "label": STAGE_CN["closing"]})
        for persona in self.personas:
            await self._run_turn(persona, "closing")
            self.last_speaker = persona["id"]

    def _validate_verdict(self, verdict: VerdictOut) -> list[str]:
        """检查裁判是否给出可追溯的评分依据与焦点裁决。"""
        problems: list[str] = []
        persona_ids = {p["id"] for p in self.personas}
        own_claims: dict[str, set[str]] = {}
        for claim in self.claims:
            own_claims.setdefault(claim.get("speaker", ""), set()).add(
                claim.get("id", "")
            )
        for row in verdict.scores:
            if row.debater_id not in persona_ids:
                problems.append(f"评分里的 debater_id={row.debater_id} 不在辩手名单里")
                continue
            if not row.reason.strip():
                problems.append(f"{row.debater_id} 缺少评分依据 reason")
            own = own_claims.get(row.debater_id, set())
            invalid = [ref for ref in row.claim_refs if ref not in own]
            if invalid:
                problems.append(
                    f"{row.debater_id} 的 claim_refs 含不属于该辩手的论点："
                    + "、".join(invalid)
                )
            if own and not any(ref in own for ref in row.claim_refs):
                problems.append(
                    f"{row.debater_id} 的 claim_refs 至少引用 1 条自己的论点"
                )
        scored_ids = {row.debater_id for row in verdict.scores}
        missing_scorers = [
            p.get("name", p["id"]) for p in self.personas if p["id"] not in scored_ids
        ]
        if missing_scorers:
            problems.append("缺少这些辩手的评分：" + "、".join(missing_scorers))
        if self.attacks:
            if not verdict.clash_rulings:
                problems.append("交锋列表非空，clash_rulings 至少给出 1 条焦点裁决")
            elif len(verdict.clash_rulings) > 3:
                problems.append("clash_rulings 最多 3 条")
            attack_ids = {a.get("id") for a in self.attacks}
            for ruling in verdict.clash_rulings:
                if ruling.attack_id not in attack_ids:
                    problems.append(
                        f"clash_rulings 引用了不存在的 attack_id={ruling.attack_id}"
                    )
                if not ruling.question.strip() or not ruling.reason.strip():
                    problems.append(
                        f"焦点裁决 {ruling.attack_id or '?'} 的 question / reason 不能为空"
                    )
        elif verdict.clash_rulings:
            problems.append("没有交锋时 clash_rulings 应为空")
        return problems

    def _sanitize_verdict(self, verdict: VerdictOut) -> None:
        """模型两次输出仍不合规时，丢弃无法核验的引用，保留可用结果。"""
        own_claims: dict[str, set[str]] = {}
        for claim in self.claims:
            own_claims.setdefault(claim.get("speaker", ""), set()).add(
                claim.get("id", "")
            )
        for row in verdict.scores:
            own = own_claims.get(row.debater_id, set())
            row.claim_refs = [ref for ref in row.claim_refs if ref in own]
            row.reason = row.reason.strip()
        attack_ids = {a.get("id") for a in self.attacks}
        clean = []
        seen: set[str] = set()
        for ruling in verdict.clash_rulings:
            if (
                ruling.attack_id not in attack_ids
                or ruling.attack_id in seen
                or not ruling.question.strip()
                or not ruling.reason.strip()
            ):
                continue
            clean.append(ruling)
            seen.add(ruling.attack_id)
        verdict.clash_rulings = clean[:3]

    async def _verdict(self) -> None:
        self.stage = "verdict"
        self.emit({"type": "stage", "stage": "verdict", "label": "主持人点评"})
        last_error: Optional[str] = None
        verdict_obj: Optional[VerdictOut] = None
        clashes_text = self._clash_text()
        for attempt in range(2):
            messages = build_judge_messages(
                topic=self.topic,
                personas=self.personas,
                transcript_text=self._transcript_text(),
                ledger_text=self._ledger_text(),
                votes=dict(self.votes),
                heckles=list(self.heckles),
                host_name=self.host.get("name", config.HOST_NAME),
                host_traits=self.host.get("traits", ""),
                clashes_text=clashes_text,
                prev_error=last_error or "",
            )
            candidate: Optional[VerdictOut] = None
            try:
                if config.MOCK:
                    text = mock.mock_verdict_text(
                        self.personas,
                        self.votes,
                        attacks=self.attacks,
                        claims=self.claims,
                    )
                else:
                    text = await llm.chat_json(messages, max_tokens=1600)
                candidate = VerdictOut.model_validate(extract_json_object(text))
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                logger.warning("裁判结果解析失败（第 %s 次）：%s", attempt + 1, exc)
                continue
            problems = self._validate_verdict(candidate)
            if not problems:
                verdict_obj = candidate
                break
            last_error = "；".join(problems)
            logger.warning(
                "裁判结果缺少必要内容（第 %s 次）：%s", attempt + 1, last_error
            )
            if attempt == 1:
                self._sanitize_verdict(candidate)
                verdict_obj = candidate
                break
        if verdict_obj is None:
            raise RuntimeError(f"裁判结果生成失败：{last_error}")
        for row in verdict_obj.scores:
            if not row.total:
                row.total = row.logic + row.eloquence + row.humor + row.presence
        self.verdict = verdict_obj.model_dump()
        self.emit({"type": "verdict", "verdict": self.verdict})

    # ------------------------------------------------------------------ 主流程
    async def run(self) -> None:
        self.started = True
        try:
            self.emit(
                {
                    "type": "meta",
                    "session_id": self.session_id,
                    "topic": self.topic,
                    "rounds": self.rounds,
                    "personas": self.personas,
                    "host": self.host,
                    "mock": config.MOCK,
                    "quality_checks": self.quality_checks,
                    "semantic_check": self.semantic_check,
                }
            )
            await self._opening()
            await self._free_debate()
            await self._closing()
            await self._verdict()
            self.stage = "done"
        except Exception as exc:
            self.emit({"type": "error", "message": str(exc)})
            self.stage = "error"
        finally:
            self.done = True
            self.emit({"type": "done"})

    # ------------------------------------------------------------------ 导出
    def export_markdown(self) -> str:
        stage_title = {"opening": "开篇立论", "debate": "自由辩论", "closing": "结辩陈词"}
        lines = [
            "# 《辞锋 Witblade》辩论记录",
            "",
            f"- 话题：{self.topic}",
            f"- 主持人：{self.host.get('name', '—')}",
            f"- 场次：{self.session_id}",
            f"- 票数：支持 {self.votes['pro']} / 反对 {self.votes['con']} / 笑死 {self.votes['laugh']}",
            f"- 导出时间：{time.strftime('%Y-%m-%d %H:%M:%S')}",
            "",
        ]
        if self.heckles:
            lines += ["## 观众插话", ""] + [f"- {h}" for h in self.heckles] + [""]
        lines += ["## 辩论记录", ""]
        for turn in self.transcript:
            lines.append(
                f"### [{stage_title.get(turn['stage'], turn['stage'])}] "
                f"{turn['speaker_name']}（{SIDE_CN[turn['side']]}）"
            )
            lines.append("")
            lines.append(f"**论点**：{turn['claim']}")
            lines.append("")
            lines.append(turn["argument"])
            breakdown = []
            for field, label in (
                ("evidence", "论据"),
                ("warrant", "推理"),
                ("impact", "影响"),
            ):
                value = str(turn.get(field) or "").strip()
                if value:
                    breakdown.append(f"- **{label}**：{value}")
            if breakdown:
                lines.append("")
                lines += breakdown
            if turn.get("attack_type"):
                type_cn = ATTACK_TYPE_CN.get(
                    turn["attack_type"], turn["attack_type"]
                )
                lines.append("")
                lines.append(f"- **攻击类型**：{type_cn}")
            if turn.get("one_liner"):
                lines.append("")
                lines.append(f"> 金句：{turn['one_liner']}")
            if turn.get("rebuttal_to"):
                lines.append("")
                lines.append(f"（回应 {turn['rebuttal_to']}）")
            lines.append("")
        if self.attacks:
            lines += ["## 论点反驳关系", "", "```mermaid", "graph LR"]
            names = {p["id"]: p["name"] for p in self.personas}
            for claim in self.claims:
                text = (
                    claim["text"]
                    .replace('"', "'")
                    .replace("[", "(")
                    .replace("]", ")")
                    .replace("\n", " ")
                )
                label = f"{claim['id']} {names.get(claim['speaker'], claim['speaker'])}：{text[:18]}"
                lines.append(f'  {claim["id"]}["{label}"]')
            for attack in self.attacks:
                lines.append(
                    f'  {attack["source_claim"]} --> {attack["target_claim"]}'
                )
            lines += ["```", ""]
        if self.host_comments:
            lines += ["## 主持人半场点评", ""]
            for item in self.host_comments:
                lines.append(
                    f"- 第 {item.get('round', '?')} 轮后：{item.get('comment', '')}"
                )
            lines.append("")
        if self.verdict:
            lines += ["## 主持人点评", ""]
            names = {p["id"]: p["name"] for p in self.personas}
            lines.append(f"- 最佳辩手：{names.get(self.verdict.get('best_debater', ''), '—')}")
            for row in self.verdict.get("scores", []):
                lines.append(
                    f"- {names.get(row['debater_id'], row['debater_id'])}："
                    f"逻辑 {row.get('logic')} / 口才 {row.get('eloquence')} / "
                    f"幽默 {row.get('humor')} / 控场 {row.get('presence')} / 总分 {row.get('total')}"
                )
            reasons = []
            for row in self.verdict.get("scores", []):
                reason = str(row.get("reason") or "").strip()
                if not reason:
                    continue
                refs = row.get("claim_refs") or []
                ref_text = f"（依据 {'、'.join(refs)}）" if refs else ""
                reasons.append(
                    f"- {names.get(row['debater_id'], row['debater_id'])}："
                    f"{reason}{ref_text}"
                )
            if reasons:
                lines += ["", "**评分依据**：", ""] + reasons
            rulings = self.verdict.get("clash_rulings") or []
            if rulings:
                lines += ["", "**焦点裁决**：", ""]
                for ruling in rulings:
                    winner = WINNER_CN.get(
                        ruling.get("winner_side", "draw"), "势均力敌"
                    )
                    lines.append(
                        f"- {ruling.get('question', '焦点交锋')}（{winner}）："
                        f"{ruling.get('reason', '')}"
                    )
            if self.verdict.get("golden_lines"):
                lines += ["", "**金句榜**："] + [f"- {g}" for g in self.verdict["golden_lines"]]
            if self.verdict.get("verdict"):
                lines += ["", f"**裁决**：{self.verdict['verdict']}"]
            if self.verdict.get("summary"):
                lines += ["", f"**总结**：{self.verdict['summary']}"]
            lines.append("")
        lines += [
            "---",
            "> 注：本场为 AI 角色演绎，非真实历史人物原话，仅供娱乐与学习。",
        ]
        return "\n".join(lines)


def create_session(
    topic: str,
    rounds: int,
    debater_ids: list[str] | None = None,
    host_id: str | None = None,
    sides: list[str] | None = None,
    semantic_check: bool = False,
    quality_checks: bool = True,
) -> DebateSession:
    personas, host = build_cast(
        debater_ids=debater_ids, sides=sides, host_id=host_id
    )
    session_id = f"d{int(time.time() * 1000) % 100000000:08d}"
    session = DebateSession(
        session_id=session_id,
        topic=topic,
        rounds=rounds,
        personas=personas,
        host=host,
        semantic_check=semantic_check,
        quality_checks=quality_checks,
    )
    SESSIONS[session_id] = session
    session._persist()
    return session
