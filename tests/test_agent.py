from __future__ import annotations

import json
import pytest

from app.agent import SentimentAgent
from app.config import settings
from app.models import EmotionLabel, SentimentLabel
from app.scoring import score_and_priority
from app.models import PriorityLevel


@pytest.mark.parametrize(
    "text,expected_priority",
    [
        (
            "Your service is terrible and I cannot access my account.",
            PriorityLevel.P2,
        ),
        ("There is a payment issue on my card.", PriorityLevel.P2),
        ("The app UI is a bit confusing sometimes.", PriorityLevel.P3),
    ],
)
def test_score_and_priority_deterministic(text, expected_priority):
    score, priority = score_and_priority(text)
    assert isinstance(score, int)
    assert 0 <= score <= 100
    assert priority == expected_priority


class _DummyResult:
    def __init__(self, output_text: str) -> None:
        self.output_text = output_text


class _DummyRunner:
    async def run(self, user_input: str, timeout: int):  # noqa: ARG002
        # Deliberately return mismatched urgency/priority to ensure
        # SentimentAgent uses deterministic scoring logic instead.
        return _DummyResult(
            json.dumps(
                {
                    "sentiment": "negative",
                    "emotion": "anger",
                    "urgency_score": 1,
                    "priority": "P3",
                    "reasoning": "Customer is upset and cannot access account.",
                }
            )
        )


@pytest.mark.asyncio
async def test_analyze_text_uses_model_labels_and_deterministic_scoring():
    agent = SentimentAgent.__new__(SentimentAgent)
    agent._runner = _DummyRunner()

    text = "Your service is terrible and I cannot access my account!!"
    result = await SentimentAgent.analyze_text(agent, text)
    expected_score, expected_priority = score_and_priority(text)

    assert result.sentiment == SentimentLabel.negative
    assert result.emotion == EmotionLabel.anger
    assert result.urgency_score == expected_score
    assert result.priority == expected_priority


@pytest.mark.asyncio
async def test_analyze_text_applies_duplicate_boost():
    agent = SentimentAgent.__new__(SentimentAgent)
    agent._runner = _DummyRunner()

    text = "The app UI is a bit confusing sometimes."
    result = await SentimentAgent.analyze_text(agent, text, duplicate_count=25)
    assert result.priority == PriorityLevel.P2
    assert "duplicate_count=25" in result.reasoning
    assert "priority was boosted by one level" in result.reasoning


@pytest.mark.asyncio
async def test_analyze_text_offline_fallback_without_runner():
    original_mode = settings.agent_mode
    settings.agent_mode = "offline"
    try:
        agent = SentimentAgent.__new__(SentimentAgent)
        agent._runner = None
        text = "I am furious and cannot access my account."
        result = await SentimentAgent.analyze_text(agent, text)
        assert result.sentiment == SentimentLabel.negative
        assert result.emotion in {EmotionLabel.anger, EmotionLabel.frustration}
        assert "offline heuristic classifier" in result.reasoning.lower()
    finally:
        settings.agent_mode = original_mode

