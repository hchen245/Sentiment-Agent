from __future__ import annotations

import re
from typing import Tuple

from .models import PriorityLevel


ACCOUNT_LOCK_REGEX = re.compile(
    r"(account (locked|lock(ed)? out|suspended|disabled)|cannot access my account)",
    re.IGNORECASE,
)
PAYMENT_ISSUE_REGEX = re.compile(
    r"(payment (failed|issue|problem)|charged twice|billing issue|refund)",
    re.IGNORECASE,
)
SECURITY_ISSUE_REGEX = re.compile(
    r"(fraud|hacked|unauthorized|identity theft|security (issue|breach|problem))",
    re.IGNORECASE,
)
THREATENING_LANGUAGE_REGEX = re.compile(
    r"(lawsuit|sue you|report you|cancel.*account|switching to competitor)",
    re.IGNORECASE,
)
STRONG_EMOTION_REGEX = re.compile(
    r"(furious|outraged|disgusted|devastated|unacceptable|terrible|horrible|worst)",
    re.IGNORECASE,
)


def clamp_score(score: int) -> int:
    return max(0, min(100, score))


def compute_urgency_score(text: str) -> int:
    """Compute an urgency score from 0-100 based on heuristic rules."""
    text = text.strip()
    score = 0

    if ACCOUNT_LOCK_REGEX.search(text):
        score += 30
    if PAYMENT_ISSUE_REGEX.search(text):
        score += 25
    if SECURITY_ISSUE_REGEX.search(text):
        score += 40
    if THREATENING_LANGUAGE_REGEX.search(text):
        score += 20
    if STRONG_EMOTION_REGEX.search(text):
        score += 15

    # Multiple exclamation marks
    if "!!" in text or re.search(r"!{2,}", text):
        score += 10

    # Normalize to 0-100
    return clamp_score(score)


def map_score_to_priority(score: int) -> PriorityLevel:
    """Map urgency score into discrete priority levels."""
    score = clamp_score(score)
    if 0 <= score <= 24:
        return PriorityLevel.P3
    if 25 <= score <= 49:
        return PriorityLevel.P2
    if 50 <= score <= 74:
        return PriorityLevel.P1
    return PriorityLevel.P0


def boost_priority_for_duplicates(
    priority: PriorityLevel, duplicate_count: int
) -> PriorityLevel:
    """
    Apply duplicate severity boost:
    if duplicate_count > 20, increase priority by one level (cap at P0).
    """
    if duplicate_count <= 20:
        return priority

    priority_order = [
        PriorityLevel.P3,
        PriorityLevel.P2,
        PriorityLevel.P1,
        PriorityLevel.P0,
    ]
    idx = priority_order.index(priority)
    return priority_order[min(idx + 1, len(priority_order) - 1)]


def score_and_priority(text: str, duplicate_count: int = 0) -> Tuple[int, PriorityLevel]:
    score = compute_urgency_score(text)
    priority = map_score_to_priority(score)
    priority = boost_priority_for_duplicates(priority, duplicate_count)
    return score, priority

