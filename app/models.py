"""数据结构：用 pydantic 校验模型的结构化输出（辩手发言、裁判结果）。"""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

Stage = Literal["opening", "debate", "closing"]
Side = Literal["pro", "con"]
WinnerSide = Literal["pro", "con", "draw"]

# 自由辩论的“反驳动作”类型。代码用于模型与评测，中文用于提示词和界面。
ATTACK_TYPE_CN: dict[str, str] = {
    "challenge_premise": "质疑前提",
    "weaken_evidence": "削弱论据",
    "flawed_reasoning": "指出推理漏洞",
    "concede_rebut": "让步反驳",
    "counter_impact": "反打影响",
}
ATTACK_CN_TO_CODE = {label: code for code, label in ATTACK_TYPE_CN.items()}

WINNER_CN: dict[str, str] = {
    "pro": "正方占优",
    "con": "反方占优",
    "draw": "势均力敌",
}


def _clean_text(value) -> str:
    """把模型可能输出的字符串 / 字符串列表统一为去掉首尾空白的文本。"""
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return "；".join(
            str(item).strip() for item in value if str(item).strip()
        )
    return str(value).strip()


class TurnOut(BaseModel):
    stage: Stage
    stance: Side
    claim: str
    argument: str
    # 论证骨架：论据 → 推理 → 影响。旧版快照没有这些字段时按空字符串读取。
    evidence: str = ""
    warrant: str = ""
    impact: str = ""
    # 只有自由辩论阶段必须填写；开篇立论与结辩为 None。
    attack_type: Optional[str] = None
    rebuttal_to: Optional[str] = None
    one_liner: str = ""
    confidence: float = 0.5

    @field_validator("claim", "argument")
    @classmethod
    def _not_empty(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            raise ValueError("字段不能为空")
        return v

    @field_validator("evidence", "warrant", "impact", mode="before")
    @classmethod
    def _clean_argument_part(cls, v) -> str:
        return _clean_text(v)

    @field_validator("attack_type", mode="before")
    @classmethod
    def _clean_attack_type(cls, v) -> Optional[str]:
        if v is None:
            return None
        text = str(v).strip()
        if not text or text.lower() in {"null", "none", "无", "-"}:
            return None
        text = ATTACK_CN_TO_CODE.get(text, text)
        if text not in ATTACK_TYPE_CN:
            allowed = " / ".join(ATTACK_TYPE_CN)
            raise ValueError(f"attack_type 只能是 {allowed} 或 null")
        return text

    @field_validator("one_liner")
    @classmethod
    def _clean_line(cls, v: str) -> str:
        return (v or "").strip()

    @field_validator("rebuttal_to", mode="before")
    @classmethod
    def _clean_target(cls, v):
        if v is None:
            return None
        text = str(v).strip()
        if not text or text.lower() in {"null", "none", "无", "-"}:
            return None
        return text

    @field_validator("confidence", mode="before")
    @classmethod
    def _clamp(cls, v):
        try:
            f = float(v)
        except (TypeError, ValueError):
            f = 0.5
        return max(0.0, min(1.0, f))


class ScoreRow(BaseModel):
    debater_id: str
    logic: float = 0.0
    eloquence: float = 0.0
    humor: float = 0.0
    presence: float = 0.0
    total: float = 0.0
    # 评分依据：具体指出论证表现，并回指该辩手自己的论点 id。
    reason: str = ""
    claim_refs: list[str] = Field(default_factory=list)

    @field_validator("reason", mode="before")
    @classmethod
    def _clean_reason(cls, v) -> str:
        return _clean_text(v)

    @field_validator("claim_refs", mode="before")
    @classmethod
    def _clean_refs(cls, v) -> list[str]:
        if v is None:
            return []
        if isinstance(v, str):
            raw = re.split(r"[,，、\s]+", v)
        elif isinstance(v, (list, tuple, set)):
            raw = [str(item).strip() for item in v]
        else:
            return []
        refs: list[str] = []
        for item in raw:
            if item and item not in refs:
                refs.append(item)
        return refs[:5]


class ClashRuling(BaseModel):
    attack_id: str = ""
    question: str = ""
    winner_side: WinnerSide = "draw"
    reason: str = ""

    @field_validator("attack_id", mode="before")
    @classmethod
    def _clean_attack_id(cls, v) -> str:
        if v is None:
            return ""
        text = str(v).strip()
        if text.lower() in {"null", "none", "无", "-"}:
            return ""
        return text

    @field_validator("question", "reason", mode="before")
    @classmethod
    def _clean_clash_text(cls, v) -> str:
        return _clean_text(v)

    @field_validator("winner_side", mode="before")
    @classmethod
    def _normalize_winner(cls, v) -> str:
        if v is None:
            return "draw"
        text = str(v).strip().lower()
        if text in {"正", "正方", "pro"}:
            return "pro"
        if text in {"反", "反方", "con"}:
            return "con"
        if text in {"平", "平局", "势均力敌", "draw"}:
            return "draw"
        return text


class VerdictOut(BaseModel):
    scores: list[ScoreRow] = Field(default_factory=list)
    best_debater: str = ""
    golden_lines: list[str] = Field(default_factory=list)
    clash_rulings: list[ClashRuling] = Field(default_factory=list)
    verdict: str = ""
    summary: str = ""
