"""数据结构：用 pydantic 校验模型的结构化输出（辩手发言、裁判结果）。"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, field_validator

Stage = Literal["opening", "debate", "closing"]
Side = Literal["pro", "con"]


class TurnOut(BaseModel):
    stage: Stage
    stance: Side
    claim: str
    argument: str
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


class VerdictOut(BaseModel):
    scores: list[ScoreRow] = []
    best_debater: str = ""
    golden_lines: list[str] = []
    verdict: str = ""
    summary: str = ""
