from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, validator


class SentimentLabel(str, Enum):
    positive = "positive"
    negative = "negative"
    neutral = "neutral"


class EmotionLabel(str, Enum):
    anger = "anger"
    frustration = "frustration"
    sadness = "sadness"
    confusion = "confusion"
    fear = "fear"
    neutral = "neutral"
    happiness = "happiness"


class PriorityLevel(str, Enum):
    P0 = "P0"  # Critical
    P1 = "P1"  # High
    P2 = "P2"  # Medium
    P3 = "P3"  # Low


class AnalyzeRequest(BaseModel):
    text: str = Field(..., description="Customer complaint text")
    duplicate_count: int = Field(
        default=0,
        ge=0,
        description="Number of similar complaints detected in recent window.",
    )

    @validator("text")
    def validate_text(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Text must not be empty.")
        return v.strip()


class SentimentAnalysis(BaseModel):
    sentiment: SentimentLabel
    emotion: EmotionLabel
    urgency_score: int = Field(ge=0, le=100)
    priority: PriorityLevel
    reasoning: str


class AnalyzeResponse(SentimentAnalysis):
    pass


class BatchAnalyzeRequest(BaseModel):
    texts: List[str] = Field(..., description="List of complaint texts")
    duplicate_counts: Optional[List[int]] = Field(
        default=None,
        description="Optional duplicate counts aligned by index to texts.",
    )

    @validator("texts")
    def validate_texts(cls, v: List[str]) -> List[str]:
        cleaned = [t.strip() for t in v if t and t.strip()]
        if not cleaned:
            raise ValueError("At least one non-empty text is required.")
        return cleaned

    @validator("duplicate_counts")
    def validate_duplicate_counts(cls, v: Optional[List[int]]) -> Optional[List[int]]:
        if v is None:
            return v
        if any(count < 0 for count in v):
            raise ValueError("duplicate_counts must contain non-negative integers only.")
        return v


class BatchAnalyzeResponse(BaseModel):
    results: List[SentimentAnalysis]


class ErrorResponse(BaseModel):
    detail: str
    error_code: Optional[str] = None

