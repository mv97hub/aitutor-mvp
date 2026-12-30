"""Model checks and stored brief helpers for the course creator."""

from __future__ import annotations

import re

from app.models import DEFAULT_TUTOR_MODEL, TUTOR_MODELS

KC_CHAT_MODELS = TUTOR_MODELS
DEFAULT_KC_CHAT_MODEL = DEFAULT_TUTOR_MODEL

_BRIEF = re.compile(
    r"^Outline:\s*(.*?)\nTopics:\s*(.*?)\nGoals:\s*(.*)\s*\Z",
    re.DOTALL | re.IGNORECASE,
)


def model_for_call(model: str) -> str:
    """The id sent to the provider."""
    return (model or "").strip()


def checked_model(model: str) -> str:
    chosen = model_for_call(model) or DEFAULT_KC_CHAT_MODEL
    if chosen not in KC_CHAT_MODELS:
        raise ValueError("That model is not allowed.")
    return chosen


def clean_pairs(value: object) -> list[dict]:
    """Keep pairs that have both a topic and a goal. Drop the rest."""
    if not isinstance(value, list):
        return []
    pairs: list[dict] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        topic = str(item.get("topic") or "").strip()
        goal = str(item.get("goal") or "").strip()
        if topic and goal:
            pairs.append({"topic": topic, "goal": goal})
    return pairs


def split_brief(description: str) -> dict | None:
    """Split a stored three-line description once.

    A description that is not that form stays a summary, with no pairs.
    A topic without a goal, or a goal without a topic, is dropped.
    The outline sentence becomes the summary.
    """
    match = _BRIEF.match((description or "").strip())
    if match is None:
        return None
    outline = match.group(1).strip()
    topics = [part.strip() for part in match.group(2).split(";") if part.strip()]
    goals = [part.strip() for part in match.group(3).split(";") if part.strip()]
    pairs: list[dict] = []
    for index in range(max(len(topics), len(goals))):
        topic = topics[index] if index < len(topics) else ""
        goal = goals[index] if index < len(goals) else ""
        if topic and goal:
            pairs.append({"topic": topic, "goal": goal})
    if not outline or not pairs:
        return None
    return {"description": outline, "outline": outline, "topics": pairs}
