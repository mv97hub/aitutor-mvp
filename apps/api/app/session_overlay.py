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
)

# How deep, the try cap, and the explanation check-in. Nothing else on a block.
BLOCK_FIELDS: dict[str, dict[str, tuple]] = {
    "topic_goal": {
        "explanation_depth": ("int", 1, 5),
        "max_retries_before_reveal": ("int", 1, 5),
    },
    "case_study": {
        "explanation_depth": ("int", 1, 5),
        "max_retries_before_reveal": ("int", 1, 5),
    },
    "socratic": {
        "max_retries_before_reveal": ("int", 1, 5),
    },
    "worked_example": {
        "max_retries_before_reveal": ("int", 1, 4),
    },
    "spot_the_flaw": {
        "max_retries_before_reveal": ("int", 1, 4),
    },
    "teach_back": {
        "max_retries_before_reveal": ("int", 1, 4),
    },
    "retrieval_check": {
        "max_retries_before_reveal": ("int", 1, 4),
    },
    "mcq": {
        "max_retry_attempts": ("int", 1, 4),
    },
    "passage_ela": {
        "passage_ela_max_attempts_per_step": ("int", 1, 4),
    },
    "explanation": {
        "explanation_depth": ("int", 1, 5),
        "check_in_prompt_style": (
            "enum",
            {"questions_or_elaborate", "curiosity_invitation", "brief_ready_check"},
        ),
    },
}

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


def _blocks(raw: object) -> dict:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("The block levers are an object.")
    out: dict[str, dict] = {}
    for btype, fields in raw.items():
        if btype not in BLOCK_FIELDS:
            raise ValueError(f"This session cannot change the {btype} block.")
        if not isinstance(fields, dict):
            raise ValueError(f"The {btype} levers are an object.")
        spec = BLOCK_FIELDS[btype]
        extra = [key for key in fields if key not in spec]
        if extra:
            raise ValueError(f"This session cannot change {btype}.{extra[0]}.")
        cleaned: dict[str, object] = {}
        for key, rule in spec.items():
            if key not in fields or fields[key] is None:
                continue
            if rule[0] == "int":
                cleaned[key] = _int_value(fields[key], rule[1], rule[2], f"{btype}.{key}")
            else:
                value = fields[key]
                if not isinstance(value, str) or value not in rule[1]:
                    raise ValueError(f"{btype}.{key} is not one of the choices.")
                cleaned[key] = value
        if cleaned:
            out[str(btype)] = cleaned
    return out


def normalize_session_overlay(raw: object) -> dict:
    """The levers this chat may store. An empty object means nothing was moved."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("The session overlay is an object.")
    extra = [key for key in raw if key not in {"child", "overarching", "blocks"}]
    if extra:
        raise ValueError(f"This session cannot change {extra[0]}.")
    out: dict = {}
    child = _section(raw.get("child"), _CHILD_ALLOWED, "child")
    if child:
        out["child"] = child
    overarching = _section(
        raw.get("overarching"),
        {key: set(OVERARCHING_ENUMS[key]) for key in OVERARCHING_KEYS},
        "overarching",
    )
    if overarching:
        out["overarching"] = overarching
    blocks = _blocks(raw.get("blocks"))
    if blocks:
        out["blocks"] = blocks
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
    blocks = overlay.get("blocks") if isinstance(overlay.get("blocks"), dict) else {}
    if not over and not blocks:
        return cfg
    merged = copy.deepcopy(cfg)
    overarching = merged.setdefault("overarching", {})
    for key in OVERARCHING_KEYS:
        value = over.get(key)
        if isinstance(value, str) and value in OVERARCHING_ENUMS[key]:
            overarching[key] = value
    block_root = merged.setdefault("blocks", {})
    for btype, spec in BLOCK_FIELDS.items():
        fields = blocks.get(btype)
        if not isinstance(fields, dict):
            continue
        slot = block_root.setdefault(btype, {})
        for key, rule in spec.items():
            if key not in fields:
                continue
            value = fields[key]
            if rule[0] == "int" and isinstance(value, int) and not isinstance(value, bool):
                low, high = rule[1], rule[2]
                if low <= value <= high:
                    slot[key] = value
            elif rule[0] == "enum" and isinstance(value, str) and value in rule[1]:
                slot[key] = value
    return merged
