from __future__ import annotations

from app.scoring import (
    compute_urgency_score,
    map_score_to_priority,
    boost_priority_for_duplicates,
    score_and_priority,
)
from app.models import PriorityLevel


def test_account_lock_high_urgency():
    text = "My account is locked out and I cannot access my account!"
    score = compute_urgency_score(text)
    assert score >= 30
    assert map_score_to_priority(score) in {PriorityLevel.P2, PriorityLevel.P1, PriorityLevel.P0}


def test_payment_issue_medium_urgency():
    text = "There is a payment issue and I was charged twice."
    score = compute_urgency_score(text)
    assert 25 <= score <= 74


def test_low_urgency_feedback():
    text = "Just a small suggestion about the UI."
    score = compute_urgency_score(text)
    assert 0 <= score <= 24
    assert map_score_to_priority(score) == PriorityLevel.P3


def test_duplicate_boost_increases_priority_by_one_level():
    assert boost_priority_for_duplicates(PriorityLevel.P3, 25) == PriorityLevel.P2
    assert boost_priority_for_duplicates(PriorityLevel.P2, 21) == PriorityLevel.P1
    assert boost_priority_for_duplicates(PriorityLevel.P1, 22) == PriorityLevel.P0
    assert boost_priority_for_duplicates(PriorityLevel.P0, 99) == PriorityLevel.P0


def test_score_and_priority_applies_duplicate_boost():
    text = "The app is confusing."
    _, priority_without_boost = score_and_priority(text, duplicate_count=0)
    _, priority_with_boost = score_and_priority(text, duplicate_count=30)
    assert priority_without_boost == PriorityLevel.P3
    assert priority_with_boost == PriorityLevel.P2

