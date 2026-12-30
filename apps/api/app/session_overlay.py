"""Levers for one open chat. They are not written onto the shared tutor profile."""

from __future__ import annotations

import copy
from datetime import datetime, timezone

from app.models import (
    CHALLENGE_APPETITES,
    COMMUNICATION_TONES,
    EXPLANATION_STYLES,
    RESPONSE_LENGTHS,
    effective_child_profile,
)
from app.tutor_profile import OVERARCHING_ENUMS

CHILD_KEYS = (
    "response_length",
    "challenge_appetite",
    "explanation_style",
    "communication_tone",
)

OVERARCHING_KEYS = (
    "scaffolding_escalation",
    "stay_on_course",
    "encouragement_style",
    "check_in_prompt_style",
)

CHECK_IN_CHOICES = {"questions_or_elaborate", "curiosity_invitation", "brief_ready_check"}

_CHILD_ALLOWED = {
    "response_length": set(RESPONSE_LENGTHS),
    "challenge_appetite": set(CHALLENGE_APPETITES),
    "explanation_style": set(EXPLANATION_STYLES),
    "communication_tone": set(COMMUNICATION_TONES),
}


class OverlayStudent:
    """A stand-in child so the prompt can use session levers without saving them."""

    def __init__(self, student, child_profile: dict):
        self.id = getattr(student, "id", None)
        self.slug = getattr(student, "slug", "")
        self.display_name = getattr(student, "display_name", "Learner")
        self.age = getattr(student, "age", None)
        self.reading_level = getattr(student, "reading_level", "") or ""
        self.modality = getattr(student, "modality", "") or ""
        self.interests = list(getattr(student, "interests", None) or [])
        self.child_profile = child_profile


def _int_value(value: object, low: int, high: int, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} is a whole number from {low} to {high}.")
    if value < low or value > high:
        raise ValueError(f"{label} is a whole number from {low} to {high}.")
    return value


def _section(raw: object, allowed: dict[str, set[str]], label: str) -> dict:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError(f"The {label} levers are an object.")
    extra = [key for key in raw if key not in allowed]
    if extra:
        raise ValueError(f"This session cannot change {label}.{extra[0]}.")
    out: dict[str, str] = {}
    for key, choices in allowed.items():
        if key not in raw or raw[key] is None:
            continue
        value = raw[key]
        if not isinstance(value, str) or value not in choices:
            raise ValueError(f"{label}.{key} is not one of the choices.")
        out[key] = value
    return out


def normalize_session_overlay(raw: object) -> dict:
    """The levers this chat may store. An empty object means nothing was moved."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("The session overlay is an object.")
    extra = [key for key in raw if key not in {"child", "overarching"}]
    if extra:
        raise ValueError(f"This session cannot change {extra[0]}.")
    out: dict = {}
    child = _section(raw.get("child"), _CHILD_ALLOWED, "child")
    if child:
        out["child"] = child
    raw_over = raw.get("overarching")
    depth = None
    if isinstance(raw_over, dict) and "explanation_depth" in raw_over:
        raw_over = dict(raw_over)
        depth = raw_over.pop("explanation_depth")
    overarching = _section(
        raw_over,
        {
            **{key: set(OVERARCHING_ENUMS[key]) for key in ("scaffolding_escalation", "stay_on_course", "encouragement_style")},
            "check_in_prompt_style": CHECK_IN_CHOICES,
        },
        "overarching",
    )
    if depth is not None:
        overarching["explanation_depth"] = _int_value(depth, 1, 5, "overarching.explanation_depth")
    if overarching:
        out["overarching"] = overarching
    return out


def save_session_overlay(session, raw: object) -> dict:
    """Store the levers. The step, the tries, and the reveals stay where they are."""
    cleaned = normalize_session_overlay(raw)
    session.session_overlay = cleaned
    session.updated_at = datetime.now(timezone.utc)
    return cleaned


def student_for_overlay(student, overlay: object):
    """The same child, with length, challenge, explain-with, and tone laid over."""
    if student is None or not isinstance(overlay, dict):
        return student
    child = overlay.get("child")
    if not isinstance(child, dict) or not child:
        return student
    current = effective_child_profile(student)
    merged = dict(current)
    changed = False
    for key, choices in _CHILD_ALLOWED.items():
        value = child.get(key)
        if isinstance(value, str) and value in choices and merged.get(key) != value:
            merged[key] = value
            changed = True
    if not changed:
        return student
    return OverlayStudent(student, merged)


def overlay_tutor_config(cfg: dict, overlay: object) -> dict:
    """A copy of the tutor config with this chat's levers on top. The original stays."""
    if not isinstance(cfg, dict) or not isinstance(overlay, dict) or not overlay:
        return cfg
    over = overlay.get("overarching") if isinstance(overlay.get("overarching"), dict) else {}
    if not over:
        return cfg
    merged = copy.deepcopy(cfg)
    overarching = merged.setdefault("overarching", {})
    for key in ("scaffolding_escalation", "stay_on_course", "encouragement_style"):
        value = over.get(key)
        if isinstance(value, str) and value in OVERARCHING_ENUMS[key]:
            overarching[key] = value
    check_in = over.get("check_in_prompt_style")
    if isinstance(check_in, str) and check_in in CHECK_IN_CHOICES:
        overarching["check_in_prompt_style"] = check_in
    depth = over.get("explanation_depth")
    if isinstance(depth, int) and not isinstance(depth, bool) and 1 <= depth <= 5:
        overarching["explanation_depth"] = depth
    return merged
