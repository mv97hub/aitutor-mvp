"""Child-turn cues for a goals lesson: stuck nudges, a bare yes, and start-over."""

from __future__ import annotations

import re

_SPACE = re.compile(r"\s+")
_BARE_YES = re.compile(
    r"^(?:yes|yeah|yep|yup|ok|okay|sure|k|ready)(?:\s+(?:please|thanks|thank you))?$",
    re.I,
)
_START_OVER = re.compile(
    r"\b(?:start over|start again|begin again|from the beginning|restart(?: the lesson)?)\b",
    re.I,
)
_STUCK_NUDGES = {
    "what's next",
    "whats next",
    "what should we do next",
}
_QUESTION = re.compile(r"\?")


def _norm(text: object) -> str:
    return _SPACE.sub(" ", str(text or "")).strip()


def _fold(text: object) -> str:
    return _norm(text).casefold().rstrip("?.! ")


def is_stuck_nudge(text: object) -> bool:
    return _fold(text) in _STUCK_NUDGES


def is_bare_yes(text: object) -> bool:
    return bool(_BARE_YES.match(_fold(text)))


def is_start_over(text: object) -> bool:
    return bool(_START_OVER.search(_norm(text)))


def tutor_asked_question(text: object) -> bool:
    return bool(_QUESTION.search(str(text or "")))


def last_tutor_question(text: object) -> str:
    raw = _norm(text)
    if not raw:
        return ""
    parts = [part.strip() for part in re.split(r"(?<=[?])\s+", raw) if part.strip()]
    questions = [part for part in parts if part.endswith("?")]
    if questions:
        return questions[-1]
    sentences = [part.strip() for part in re.split(r"(?<=[.!])\s+", raw) if part.strip()]
    return sentences[-1] if sentences else raw


def shorter_question(text: object) -> str:
    question = last_tutor_question(text)
    words = question.split()
    if len(words) <= 14:
        return question if question.endswith("?") else f"{question}?"
    clipped = " ".join(words[:14]).rstrip(".,;:")
    return clipped if clipped.endswith("?") else f"{clipped}?"


def unmet_finish_goal(state: dict, spec: dict) -> dict | None:
    """The first must-have outcome still below the lesson finish depth."""
    from app.item_spec import depth_rank, finish_depth_of, tutor_spec

    spec = tutor_spec(spec) if spec else {"outcomes": []}
    finish = depth_rank(finish_depth_of(spec)) or 1
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    rows = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    for item in rows or []:
        if not isinstance(item, dict) or str(item.get("priority") or "core") == "stretch":
            continue
        goal_id = str(item.get("id") or "")
        row = goals.get(goal_id) if isinstance(goals.get(goal_id), dict) else {}
        shown = depth_rank(row.get("depth_shown") or row.get("level_shown"))
        if shown < finish:
            return {
                "id": goal_id,
                "label": str(item.get("text") or item.get("child_text") or "this outcome"),
                "child_text": str(item.get("child_text") or item.get("text") or "this outcome"),
                "shown": shown,
                "missing": missing_piece_hint(shown),
            }
    return None


def missing_piece_hint(shown: int) -> str:
    """Name the gap still open, without stating the answer."""
    if shown <= 0:
        return "the basic picture of this goal"
    if shown == 1:
        return "why this happens, or how you would use it"
    return "the limit of this idea"


def stuck_nudge_question(unfinished: dict) -> str:
    shown = int(unfinished.get("shown") or 0)
    task = str(unfinished.get("child_text") or unfinished.get("label") or "this goal").rstrip(".!?")
    if shown <= 0:
        asked = task[0].lower() + task[1:] if task else "what this goal asks"
        return f"In one sentence, {asked}?"
    if shown == 1:
        return "Why does that happen?"
    return "When would that stop working?"


def stuck_nudge_reply(unfinished: dict) -> str:
    """Name the unfinished goal, hint at the gap, and ask one short question."""
    label = str(unfinished.get("label") or "this outcome").rstrip(".!?")
    hint = str(unfinished.get("missing") or missing_piece_hint(int(unfinished.get("shown") or 0)))
    return f"One goal is still open: {label}. The missing piece is {hint}. {stuck_nudge_question(unfinished)}"


def deeper_ask_line(goal: dict | None) -> str:
    body = goal if isinstance(goal, dict) else {}
    label = str(body.get("text") or body.get("child_text") or "this idea").rstrip(".!?")
    deeper = str(body.get("deeper") or "").strip()
    if deeper:
        return f"In your own words, explain or use this: {deeper}"
    return f"In your own words, explain why {label} works, or use it in a new case."


def missing_piece_line(goal: dict | None, child_text: object = "") -> str:
    body = goal if isinstance(goal, dict) else {}
    success = body.get("success") if isinstance(body.get("success"), dict) else {}
    line = str(success.get("line") or body.get("deeper") or body.get("basic") or "").strip()
    if line:
        return line
    return "the missing piece of this outcome"
