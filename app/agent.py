from __future__ import annotations

import json
from typing import Any, Dict

from google.adk.agents import Agent as AdkAgent
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.api_core.exceptions import GoogleAPIError
from google.genai import types

from .config import settings
from .models import EmotionLabel, SentimentAnalysis, SentimentLabel
from .prompts import SYSTEM_PROMPT
from .utils import log_structured


class SentimentAgentError(Exception):
    """Base exception for sentiment agent errors."""


class ModelResponseParseError(SentimentAgentError):
    """Raised when the LLM returns invalid or unexpected JSON."""


class SentimentAgent:
    """Wrapper around Google ADK Agent to perform sentiment analysis."""

    def __init__(self) -> None:
        self._agent = None
        self._session_store = None
        self._runner = None

        if settings.agent_mode == "online":
            if not settings.google_api_key:
                raise SentimentAgentError(
                    "AGENT_MODE is 'online' but GOOGLE_API_KEY is not configured."
                )
            self._initialize_online_runner()
        elif settings.agent_mode == "auto" and settings.google_api_key:
            self._initialize_online_runner()

    def _initialize_online_runner(self) -> None:
        self._agent = AdkAgent(
            name="sentiment_agent",
            model=settings.gemini_model,
            instruction=SYSTEM_PROMPT,
            description="Classifies sentiment, emotion, urgency, and priority for complaint texts.",
        )
        self._session_store = InMemorySessionService()
        self._runner = Runner(
            app_name="sentiment-agent",
            agent=self._agent,
            session_service=self._session_store,
            auto_create_session=True,
        )

    @staticmethod
    def _offline_labels(text: str) -> tuple[SentimentLabel, EmotionLabel, int, str, str]:
        """Offline fallback using deterministic local label heuristics."""
        lower = text.lower()
        sentiment = SentimentLabel.neutral
        emotion = EmotionLabel.neutral
        urgency_score = 0
        priority = "P3"
        reasoning = "Offline mode fallback used deterministic local label heuristics."

        if any(word in lower for word in ["great", "thanks", "love", "awesome", "happy"]):
            sentiment = SentimentLabel.positive
            emotion = EmotionLabel.happiness
            reasoning = "Positive wording detected in complaint text."
        elif any(word in lower for word in ["terrible", "worst", "angry", "furious", "cannot access", "locked", "hacked", "fraud"]):
            sentiment = SentimentLabel.negative
            urgency_score = 80
            priority = "P1"
            if any(word in lower for word in ["angry", "furious", "terrible", "worst"]):
                emotion = EmotionLabel.anger
            elif any(word in lower for word in ["hacked", "fraud", "security"]):
                emotion = EmotionLabel.fear
                urgency_score = 100
                priority = "P0"
            else:
                emotion = EmotionLabel.frustration
            reasoning = "Negative issue language detected by offline heuristic classifier."
        elif any(word in lower for word in ["confusing", "not sure", "unclear"]):
            sentiment = SentimentLabel.neutral
            emotion = EmotionLabel.confusion
            reasoning = "Confusion-oriented wording detected by offline heuristic classifier."

        return sentiment, emotion, urgency_score, priority, reasoning

    async def analyze_text(self, text: str, duplicate_count: int = 0) -> SentimentAnalysis:
        """Analyze sentiment, emotion, urgency, and priority for given text."""
        log_structured("sentiment_agent_request", text=text, mode=settings.agent_mode)
        if self._runner is None:
            sentiment, emotion, urgency_score, priority, reasoning = self._offline_labels(text)
        else:
            try:
                response_text = ""
                async for event in self._runner.run_async(
                    user_id="sentiment-service",
                    session_id="default",
                    new_message=types.Content(
                        role="user",
                        parts=[types.Part(text=text)],
                    ),
                ):
                    if event.content and event.content.parts:
                        for part in event.content.parts:
                            if part.text:
                                response_text = part.text
                raw_output = response_text
            except GoogleAPIError as exc:
                log_structured("gemini_api_error", error=str(exc))
                if settings.agent_mode == "online":
                    raise SentimentAgentError("Gemini API call failed in online mode") from exc
                sentiment, emotion, urgency_score, priority, reasoning = self._offline_labels(text)
                reasoning = f"{reasoning} Fallback activated due to Gemini API failure."
            except Exception as exc:  # pragma: no cover
                log_structured("gemini_unexpected_error", error=str(exc))
                if settings.agent_mode == "online":
                    raise SentimentAgentError("Unexpected error from Gemini/ADK") from exc
                sentiment, emotion, urgency_score, priority, reasoning = self._offline_labels(text)
                reasoning = f"{reasoning} Fallback activated due to unexpected model error."
            else:
                log_structured("sentiment_agent_raw_response", response=raw_output)

                try:
                    cleaned_output = raw_output.strip()
                    if cleaned_output.startswith("```"):
                        cleaned_output = cleaned_output.split("\n", 1)[1]
                    if cleaned_output.endswith("```"):
                        cleaned_output = cleaned_output.rsplit("```", 1)[0]
                    cleaned_output = cleaned_output.strip()

                    data: Dict[str, Any] = json.loads(cleaned_output)
                except json.JSONDecodeError as exc:
                    log_structured(
                        "model_response_parse_error", error=str(exc), response=raw_output
                    )
                    if settings.agent_mode == "online":
                        raise ModelResponseParseError("Model response was not valid JSON") from exc
                    sentiment, emotion, urgency_score, priority, reasoning = self._offline_labels(text)
                    reasoning = (
                        f"{reasoning} Fallback activated because model response was invalid JSON."
                    )
                else:
                    try:
                        sentiment = SentimentLabel(data["sentiment"])
                        emotion = EmotionLabel(data["emotion"])
                        reasoning = str(data["reasoning"])
                        urgency_score = int(data.get("urgency_score", 0))
                        priority = str(data.get("priority", "P3"))
                    except Exception as exc:
                        log_structured("model_response_schema_error", error=str(exc), data=data)
                        if settings.agent_mode == "online":
                            raise ModelResponseParseError(
                                "Model response did not match expected schema"
                            ) from exc
                        sentiment, emotion, urgency_score, priority, reasoning = self._offline_labels(text)
                        reasoning = (
                            f"{reasoning} Fallback activated because model response schema was invalid."
                        )

        if duplicate_count > 20:
            reasoning = (
                f"{reasoning} Duplicate complaint volume is high "
                f"(duplicate_count={duplicate_count}), so priority was boosted by one level."
            )
            if priority == "P3": priority = "P2"
            elif priority == "P2": priority = "P1"
            elif priority == "P1": priority = "P0"

        return SentimentAnalysis(
            sentiment=sentiment,
            emotion=emotion,
            urgency_score=urgency_score,
            priority=priority,
            reasoning=reasoning,
        )


sentiment_agent = SentimentAgent()