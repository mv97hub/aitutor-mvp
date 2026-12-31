"""Two five-type student memory logs for goals lessons. Test children are never written."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.graph2.state import is_harness_student_or_session
from app.models import KcGoal, KcNode, KcSession, LearnerCourseState, Student, StudentEducationalState, effective_child_profile

_SPACE = re.compile(r"\s+")
_KINDS = {"interest", "want", "stuck", "what_works", "self_view"}
_STATUSES = {"active", "cleared", "discarded"}
_SOURCES = {"child", "lesson", "tutor"}
_LESSON_CAP = 8
_LONG_TERM_CAP = 10
_SENTENCE_CAP = 80
_PACKET_LINES = 6
_PACKET_CHARS = 480
_KIND_CAP = {"interest": 2, "want": 2, "stuck": 2, "what_works": 1, "self_view": 1}
_PREFIX = {
    "interest": "Interest: ",
    "want": "Wants to learn: ",
    "stuck": "Stuck on: ",
    "what_works": "What works: ",
    "self_view": "Self view: ",
}
_KIND_LABEL = {
    "interest": "Interest",
    "want": "Want",
    "stuck": "Stuck",
    "what_works": "What works",
    "self_view": "Self view",
}
_BLOCKED = re.compile(
    r"\b(health|sick|illness|family|mother|father|parent|religion|church|mosque|god|"
    r"address|live in|lives in|money|dollar|appearance|pretty|ugly|weight)\b",
    re.I,
)
_WANT_DONE = re.compile(
    r"\b(i('m| am) done (with|learning)|i don'?t want to learn|that want is done|"
    r"i already learned|no longer want to learn)\b",
    re.I,
)
_HELP_TEXT = {
    "example": "An example helped.",
    "again": "Another explanation helped.",
    "stuck": "A small hint helped.",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(when: datetime | None = None) -> str:
    return (when or _now()).isoformat()


def _parse_time(value: object) -> datetime:
    text = str(value or "")
    try:
        when = datetime.fromisoformat(text)
    except ValueError:
        return _now()
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when


def _test_child(db: Session, student: Student | None, session: KcSession | None = None) -> bool:
    if student is None:
        return True
    return bool(student.is_test) or is_harness_student_or_session(db, student=student, session=session)


def _course_state(db: Session, student_id: uuid.UUID, goal_id: uuid.UUID) -> LearnerCourseState:
    row = db.scalar(
        select(LearnerCourseState).where(
            LearnerCourseState.student_id == student_id,
            LearnerCourseState.goal_id == goal_id,
        )
    )
    if row is None:
        row = LearnerCourseState(student_id=student_id, goal_id=goal_id, course_summary={})
        db.add(row)
        db.flush()
    return row


def _edu(db: Session, student_id: uuid.UUID) -> StudentEducationalState:
    row = db.get(StudentEducationalState, student_id)
    if row is None:
        row = StudentEducationalState(student_id=student_id, learner_memory=[])
        db.add(row)
        db.flush()
    return row


def _clip(text: object, cap: int) -> str:
    cleaned = " ".join(str(text or "").split()).strip()
    if len(cleaned) <= cap:
        return cleaned
    cut = cleaned[:cap].rstrip()
    if " " in cut and cap < len(cleaned) and not cleaned[cap].isspace():
        cut = cut.rsplit(" ", 1)[0]
    return cut[:cap].rstrip(" ,;:")


def _plain(text: object) -> str:
    return _clip(text, _SENTENCE_CAP)


def _stuck_sentence(name: object) -> str:
    lead = "The child is stuck on "
    room = _SENTENCE_CAP - len(lead) - 1
    idea = _clip(str(name or "").rstrip("."), room) or "this idea"
    while idea.split() and idea.split()[-1].casefold() in {"a", "an", "the", "of", "in", "on", "to", "for"}:
        idea = idea.rsplit(" ", 1)[0]
    return f"{lead}{idea or 'this idea'}."


def _norm(text: object) -> str:
    return _SPACE.sub(" ", str(text or "")).strip().casefold()


def _blocked(text: str) -> bool:
    return bool(_BLOCKED.search(text or ""))


def normalize_item(raw: object) -> dict | None:
    if not isinstance(raw, dict):
        return None
    kind = str(raw.get("kind") or "")
    text = _plain(raw.get("text"))
    if kind not in _KINDS or not text or _blocked(text):
        return None
    source = str(raw.get("source") or "tutor")
    if source not in _SOURCES:
        source = "tutor"
    status = str(raw.get("status") or "active")
    if status not in _STATUSES:
        status = "active"
    strength = raw.get("strength")
    if not isinstance(strength, int):
        strength = _start_strength(kind, source)
    strength = max(1, min(3, strength))
    lesson_ids = [str(item) for item in (raw.get("lesson_ids") or []) if str(item)]
    return {
        "id": str(raw.get("id") or uuid.uuid4()),
        "kind": kind,
        "text": text,
        "source": source,
        "strength": strength,
        "status": status,
        "last_reinforced": str(raw.get("last_reinforced") or _iso()),
        "course_id": str(raw.get("course_id") or ""),
        "course": str(raw.get("course") or raw.get("course_title") or ""),
        "outcome_id": str(raw.get("outcome_id") or ""),
        "outcome": str(raw.get("outcome") or ""),
        "lesson_ids": lesson_ids,
        "ready": bool(raw.get("ready", True)),
        "help_kind": str(raw.get("help_kind") or ""),
        "check_id": str(raw.get("check_id") or ""),
    }


def _same_item(left: dict, right: dict) -> bool:
    if left.get("kind") != right.get("kind"):
        return False
    if _norm(left.get("text")) == _norm(right.get("text")):
        return True
    left_outcome = str(left.get("outcome_id") or "")
    right_outcome = str(right.get("outcome_id") or "")
    return bool(left_outcome and right_outcome and left_outcome == right_outcome)


def _start_strength(kind: str, source: str) -> int:
    if source == "child" and kind in {"interest", "want", "stuck"}:
        return 2
    return 1


def _active(items: list[dict]) -> list[dict]:
    return [item for item in items if item.get("status") == "active"]


def _ready_active(items: list[dict]) -> list[dict]:
    return [item for item in _active(items) if item.get("ready", True)]


def lesson_items(session: KcSession) -> list[dict]:
    raw = session.learner_model
    rows = raw if isinstance(raw, list) else []
    items = []
    for entry in rows:
        item = normalize_item(entry)
        if item is not None:
            items.append(item)
    return items


def save_lesson_items(session: KcSession, items: list[dict]) -> None:
    session.learner_model = [item for item in items if isinstance(item, dict)]
    flag_modified(session, "learner_model")


def long_term_items(edu: StudentEducationalState | None) -> list[dict]:
    raw = edu.learner_memory if edu is not None else []
    rows = raw if isinstance(raw, list) else []
    items = []
    for entry in rows:
        item = normalize_item(entry)
        if item is not None:
            items.append(item)
    return items


def save_long_term(edu: StudentEducationalState, items: list[dict]) -> None:
    edu.learner_memory = [item for item in items if isinstance(item, dict)]
    flag_modified(edu, "learner_memory")


def _kind_count(items: list[dict], kind: str) -> int:
    return len([item for item in _active(items) if item.get("kind") == kind])


def _drop_for_cap(items: list[dict], incoming_kind: str) -> tuple[list[dict], str]:
    active = _active(items)
    if len(active) < _LESSON_CAP and _kind_count(items, incoming_kind) < _KIND_CAP.get(incoming_kind, 1):
        return items, ""
    cleared = [item for item in items if item.get("status") == "cleared"]
    if cleared:
        victim = cleared[0]
        return [item for item in items if item is not victim], "cleared"
    weak = [item for item in active if item.get("kind") in {"what_works", "self_view"}]
    old_interest = [
        item
        for item in active
        if item.get("kind") == "interest" and int(item.get("strength") or 1) <= 1
    ]
    if incoming_kind in {"interest", "what_works", "self_view"}:
        if weak:
            victim = min(weak, key=lambda item: (int(item.get("strength") or 1), str(item.get("last_reinforced") or "")))
            return [item for item in items if item is not victim], str(victim.get("kind") or "")
        if old_interest:
            victim = min(old_interest, key=lambda item: str(item.get("last_reinforced") or ""))
            return [item for item in items if item is not victim], "interest"
        return items, "blocked"
    if incoming_kind in {"want", "stuck"} and _kind_count(items, incoming_kind) >= _KIND_CAP[incoming_kind]:
        same = [item for item in active if item.get("kind") == incoming_kind]
        victim = min(same, key=lambda item: (int(item.get("strength") or 1), str(item.get("last_reinforced") or "")))
        if int(victim.get("strength") or 1) <= 1:
            return [item for item in items if item is not victim], incoming_kind
        return items, "blocked"
    if len(active) >= _LESSON_CAP:
        if weak:
            victim = min(weak, key=lambda item: (int(item.get("strength") or 1), str(item.get("last_reinforced") or "")))
            return [item for item in items if item is not victim], str(victim.get("kind") or "")
        if old_interest:
            victim = min(old_interest, key=lambda item: str(item.get("last_reinforced") or ""))
            return [item for item in items if item is not victim], "interest"
        return items, "blocked"
    return items, ""


def upsert_item(items: list[dict], incoming: dict, *, now: str | None = None, lesson_id: str = "") -> tuple[list[dict], str]:
    """Keep one item. Strengthen a repeat. Reopen a cleared stuck area at strength 2."""
    stamp = now or _iso()
    held = [item for item in items if isinstance(item, dict)]
    incoming = normalize_item(incoming) or incoming
    match = next((item for item in held if item.get("status") != "discarded" and _same_item(item, incoming)), None)
    if match is None:
        held, drop = _drop_for_cap(held, str(incoming.get("kind") or ""))
        if drop == "blocked":
            return held, ""
        created = dict(incoming)
        created["id"] = str(created.get("id") or uuid.uuid4())
        created["strength"] = int(created.get("strength") or _start_strength(str(created.get("kind") or ""), str(created.get("source") or "tutor")))
        created["status"] = "active"
        created["last_reinforced"] = stamp
        created["ready"] = True
        if lesson_id and lesson_id not in (created.get("lesson_ids") or []):
            created["lesson_ids"] = [*(created.get("lesson_ids") or []), lesson_id]
        held.append(created)
        return held, "new" if not drop else "kept"
    if match.get("status") == "cleared" and incoming.get("kind") == "stuck":
        match["status"] = "active"
        match["strength"] = 2
        match["text"] = incoming.get("text") or match.get("text")
        match["last_reinforced"] = stamp
        return held, "reopened"
    clearer = _plain(incoming.get("text"))
    rewritten = False
    if clearer and clearer != match.get("text") and (incoming.get("source") == "child" or len(clearer) <= len(str(match.get("text") or ""))):
        match["text"] = clearer
        rewritten = True
    if incoming.get("source") == "child":
        match["source"] = "child"
    if incoming.get("outcome_id") and not match.get("outcome_id"):
        match["outcome_id"] = incoming.get("outcome_id")
        match["outcome"] = incoming.get("outcome") or match.get("outcome")
    if incoming.get("help_kind"):
        match["help_kind"] = incoming.get("help_kind")
    match["status"] = "active"
    match["strength"] = min(3, int(match.get("strength") or 1) + 1)
    match["last_reinforced"] = stamp
    if lesson_id and lesson_id not in (match.get("lesson_ids") or []):
        match["lesson_ids"] = [*(match.get("lesson_ids") or []), lesson_id]
    return held, "rewritten" if rewritten else "strengthened"


def prune_short_term(items: list[dict]) -> tuple[list[dict], list[str]]:
    changes: list[str] = []
    kept = [item for item in items if item.get("status") != "cleared"]
    if len(kept) != len(items):
        changes.append("Cleared items left the lesson log.")
    active = _active(kept)
    for kind, cap in _KIND_CAP.items():
        same = [item for item in active if item.get("kind") == kind]
        while len(same) > cap:
            victim = min(same, key=lambda item: (int(item.get("strength") or 1), str(item.get("last_reinforced") or "")))
            if kind in {"want", "stuck"} and int(victim.get("strength") or 1) > 1:
                break
            kept = [item for item in kept if item is not victim]
            same = [item for item in same if item is not victim]
            changes.append(f"Dropped a {kind} item to stay under the kind cap.")
            active = _active(kept)
    while len(_active(kept)) > _LESSON_CAP:
        active = _active(kept)
        weak = [item for item in active if item.get("kind") in {"what_works", "self_view"}]
        old_interest = [item for item in active if item.get("kind") == "interest" and int(item.get("strength") or 1) <= 1]
        victim = None
        if weak:
            victim = min(weak, key=lambda item: (int(item.get("strength") or 1), str(item.get("last_reinforced") or "")))
        elif old_interest:
            victim = min(old_interest, key=lambda item: str(item.get("last_reinforced") or ""))
        if victim is None:
            break
        kept = [item for item in kept if item is not victim]
        changes.append("Dropped a weaker lesson item to stay under 8.")
    return kept, changes


def prune_long_term(items: list[dict], *, now: datetime | None = None) -> list[dict]:
    stamp = now or _now()
    kept = []
    for raw in items:
        item = normalize_item(raw)
        if item is None or item.get("status") == "discarded":
            continue
        if item.get("status") == "cleared":
            continue
        age = stamp - _parse_time(item.get("last_reinforced"))
        if age >= timedelta(days=180):
            continue
        kept.append(item)
    ready = _ready_active(kept)
    while len(ready) > _LONG_TERM_CAP:
        weak = [item for item in ready if int(item.get("strength") or 1) <= 1]
        if not weak:
            break
        victim = min(weak, key=lambda item: str(item.get("last_reinforced") or ""))
        kept = [item for item in kept if item is not victim]
        ready = _ready_active(kept)
    return kept


def _outcome_name(spec: dict, outcome_id: str) -> str:
    rows = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    for item in rows or []:
        if isinstance(item, dict) and str(item.get("id") or "") == outcome_id:
            return _plain(item.get("child_text") or item.get("text") or item.get("statement") or "this idea")
    return "this idea"


def _current_outcomes(state: dict) -> list[str]:
    ids = [str(item) for item in (state.get("last_item_ids") or []) if str(item)]
    open_id = state.get("open_check_id")
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    if open_id and isinstance(checks.get(open_id), dict):
        ids.extend(str(item) for item in (checks[open_id].get("item_ids") or []) if str(item))
    seen = []
    for item in ids:
        if item not in seen:
            seen.append(item)
    return seen


def _independent_shown(state: dict, outcome_id: str) -> bool:
    row = (state.get("goals") or {}).get(outcome_id) if isinstance(state.get("goals"), dict) else None
    if not isinstance(row, dict):
        return False
    evidence = row.get("evidence") if isinstance(row.get("evidence"), dict) else {}
    return any(str(evidence.get(kind) or "") == "independent" for kind in ("check", "own_words", "new_case"))


def _idea_named(sentence: str, idea: str) -> bool:
    words = [word for word in re.findall(r"[a-z0-9]+", _norm(idea)) if len(word) > 3]
    hay = _norm(sentence)
    return bool(words) and all(word in hay for word in words[:3])


def _log_turn(state: dict, seq: int, changes: list[str]) -> None:
    if not changes:
        changes = ["No memory change."]
    turns = [item for item in (state.get("memory_turns") or []) if isinstance(item, dict)]
    existing = next((item for item in turns if int(item.get("seq") or 0) == seq), None)
    if existing is None:
        turns.append({"seq": seq, "changes": changes})
    else:
        held = [str(item) for item in (existing.get("changes") or []) if str(item) and item != "No memory change."]
        for change in changes:
            if change not in held:
                held.append(change)
        existing["changes"] = held or ["No memory change."]
    state["memory_turns"] = turns


def _action_line(kind: str, action: str) -> str:
    label = {"interest": "Interest", "want": "Want", "stuck": "Stuck area", "what_works": "What works", "self_view": "Self view"}.get(kind, kind)
    verbs = {
        "new": "kept",
        "kept": "kept",
        "strengthened": "strengthened",
        "rewritten": "rewrote",
        "reopened": "reopened",
    }
    return f"{label} {verbs.get(action, action)}."


def _replace_singleton(items: list[dict], incoming: dict, changes: list[str], *, lesson_id: str) -> list[dict]:
    kind = str(incoming.get("kind") or "")
    current = next((item for item in _active(items) if item.get("kind") == kind), None)
    if current is None:
        items, action = upsert_item(items, incoming, lesson_id=lesson_id)
        if action:
            changes.append(_action_line(kind, action))
        return items
    if kind == "what_works" and incoming.get("help_kind") and current.get("help_kind") and incoming.get("help_kind") != current.get("help_kind"):
        if int(incoming.get("strength") or 1) < int(current.get("strength") or 1):
            changes.append("What works kept the stronger help.")
            return items
    current["status"] = "cleared"
    items, action = upsert_item(items, incoming, lesson_id=lesson_id)
    if action:
        changes.append(_action_line(kind, "rewritten" if action == "new" else action))
    return items


def _clear_stuck(items: list[dict], outcome_id: str, idea: str, changes: list[str]) -> list[dict]:
    for item in items:
        if item.get("kind") != "stuck" or item.get("status") != "active":
            continue
        held_outcome = str(item.get("outcome_id") or "")
        if outcome_id and held_outcome and held_outcome != outcome_id:
            continue
        if outcome_id and not held_outcome and idea and not _idea_named(str(item.get("text") or ""), idea):
            continue
        if not outcome_id and not held_outcome:
            continue
        item["status"] = "cleared"
        changes.append("Stuck area cleared.")
    return items


def _clear_done_wants(items: list[dict], child_text: str, changes: list[str]) -> list[dict]:
    if not _WANT_DONE.search(child_text or ""):
        return items
    hay = _norm(child_text)
    for item in items:
        if item.get("kind") != "want" or item.get("status") != "active":
            continue
        if _norm(item.get("text")) in hay or any(word in hay for word in _norm(item.get("text")).split() if len(word) > 3):
            item["status"] = "cleared"
            changes.append("Want cleared.")
    return items


def _set_help_now(state: dict, changes: list[str]) -> None:
    if state.get("help_now"):
        return
    state["help_now"] = True
    changes.append("Help now stays on This turn.")


def _clear_help_now(state: dict, changes: list[str]) -> None:
    if state.get("help_now"):
        state["help_now"] = False
        changes.append("Help now cleared.")


def _refresh_bind_flags(session: KcSession, state: dict, items: list[dict]) -> None:
    current = set(_current_outcomes(state))
    stuck_now = False
    for item in _active(items):
        if item.get("kind") != "stuck":
            continue
        outcome_id = str(item.get("outcome_id") or "")
        if outcome_id and outcome_id in current:
            stuck_now = True
            break
        if not outcome_id and current:
            names = [_outcome_name(state.get("spec") if isinstance(state.get("spec"), dict) else {}, oid) for oid in current]
            if any(_idea_named(str(item.get("text") or ""), name) for name in names):
                stuck_now = True
                break
    state["memory_stuck_now"] = stuck_now
    works = next((item for item in _active(items) if item.get("kind") == "what_works"), None)
    state["memory_what_works"] = str(works.get("text") or "") if works else ""
    del session


def notice_lesson(
    db: Session,
    session: KcSession,
    *,
    spec: dict,
    state: dict,
    phase: str,
) -> None:
    student = db.get(Student, session.student_id)
    if _test_child(db, student, session):
        return
    items = lesson_items(session)
    changes: list[str] = []
    seq = int(state.get("child_turns") or state.get("scored_through_seq") or 0)
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    current = _current_outcomes(state)
    lesson_id = str(session.id)
    course_id = str(session.goal_id)
    goal = db.get(KcGoal, session.goal_id)
    course_title = goal.title if goal is not None else ""

    if phase == "turn":
        intent = str(state.get("last_intent") or "")
        if intent in {"example", "again", "stuck"}:
            target = current[0] if current else str(state.get("last_item_ids") or [""])[0]
            state["last_help"] = {"kind": intent, "outcome_id": target, "seq": seq}
        if intent == "stuck" or (
            state.get("open_check_id")
            and any(isinstance(goals.get(goal_id), dict) and goals[goal_id].get("help_latch") for goal_id in current)
        ):
            _set_help_now(state, changes)
        elif intent != "stuck" and not state.get("open_check_id"):
            _clear_help_now(state, changes)
        last_recorded = [item for item in (state.get("last_recorded") or []) if isinstance(item, dict)]
        answered = any(item.get("what") == "check" for item in last_recorded)
        if answered:
            _clear_help_now(state, changes)
        child_text = ""
        for entry in last_recorded:
            outcome_id = str(entry.get("item_id") or "")
            row = goals.get(outcome_id) if isinstance(goals.get(outcome_id), dict) else {}
            name = _outcome_name(spec, outcome_id)
            if entry.get("what") == "check" and entry.get("result") == "rejected" and int(row.get("misses") or 0) >= 2:
                incoming = normalize_item(
                    {
                        "kind": "stuck",
                        "text": _stuck_sentence(name),
                        "source": "lesson",
                        "outcome_id": outcome_id,
                        "outcome": name,
                        "course_id": course_id,
                        "course": course_title,
                    }
                )
                if incoming:
                    items, action = upsert_item(items, incoming, lesson_id=lesson_id)
                    if action:
                        changes.append(_action_line("stuck", action))
            if entry.get("what") == "check" and entry.get("result") == "counted":
                items = _clear_stuck(items, outcome_id, name, changes)
            if entry.get("what") == "check" and entry.get("result") == "counted" and _independent_shown(state, outcome_id):
                help_row = state.get("last_help") if isinstance(state.get("last_help"), dict) else {}
                if help_row and str(help_row.get("outcome_id") or "") == outcome_id and int(help_row.get("seq") or 0) < seq:
                    help_kind = str(help_row.get("kind") or "stuck")
                    incoming = normalize_item(
                        {
                            "kind": "what_works",
                            "text": _HELP_TEXT.get(help_kind, "A small hint helped."),
                            "source": "lesson",
                            "outcome_id": outcome_id,
                            "outcome": name,
                            "help_kind": help_kind,
                            "course_id": course_id,
                            "course": course_title,
                        }
                    )
                    if incoming:
                        items = _replace_singleton(items, incoming, changes, lesson_id=lesson_id)
                    state["last_help"] = None
        checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
        latest = None
        latest_id = ""
        for check_id, check in checks.items():
            if isinstance(check, dict) and check.get("answered_seq"):
                if latest is None or int(check.get("answered_seq") or 0) >= int(latest.get("answered_seq") or 0):
                    latest = check
                    latest_id = str(check_id)
        if isinstance(latest, dict) and answered:
            seen_checks = [str(item) for item in (state.get("self_view_checks") or [])]
            if latest_id and latest_id not in seen_checks:
                sureness = str(latest.get("sureness") or "")
                correct = latest.get("correct") is True
                text = ""
                if sureness in {"pretty_sure", "certain"} and not correct:
                    text = "The child was sure and the last check was wrong."
                elif sureness == "guessing" and correct:
                    text = "The child was guessing and the last check was right."
                if text:
                    incoming = normalize_item(
                        {
                            "kind": "self_view",
                            "text": text,
                            "source": "lesson",
                            "check_id": latest_id,
                            "course_id": course_id,
                            "course": course_title,
                        }
                    )
                    if incoming:
                        items = _replace_singleton(items, incoming, changes, lesson_id=lesson_id)
                seen_checks.append(latest_id)
                state["self_view_checks"] = seen_checks
        del child_text

    if phase == "decision":
        absorbed = [str(item) for item in (state.get("memory_absorbed") or [])]
        latest_child = ""
        # latest child text is recovered from notes quotes only as a backstop; want-done uses stored last answer
        latest_child = str(state.get("last_child_text") or "")
        items = _clear_done_wants(items, latest_child, changes)
        for raw in state.get("learner_notes") or []:
            if not isinstance(raw, dict):
                continue
            key = f"{raw.get('seq')}|{raw.get('kind')}|{_norm(raw.get('text'))}|{raw.get('outcome_id') or ''}"
            if key in absorbed:
                continue
            absorbed.append(key)
            kind = str(raw.get("kind") or "")
            incoming = normalize_item(
                {
                    **raw,
                    "kind": kind,
                    "source": raw.get("source") or ("child" if raw.get("quote") else "lesson"),
                    "course_id": course_id,
                    "course": course_title,
                }
            )
            if incoming is None:
                changes.append("Note dropped by the kind or safety check.")
                continue
            if incoming.get("kind") in {"what_works", "self_view"}:
                items = _replace_singleton(items, incoming, changes, lesson_id=lesson_id)
            else:
                items, action = upsert_item(items, incoming, lesson_id=lesson_id)
                if action:
                    changes.append(_action_line(str(incoming.get("kind") or ""), action))
                elif not action:
                    changes.append("New item left unstored because the cap had no legal drop.")
        state["memory_absorbed"] = absorbed
        for dropped in state.get("dropped_notes") or []:
            if isinstance(dropped, dict):
                marker = f"dropped|{dropped.get('seq')}|{_norm(dropped.get('quote'))}"
                if marker not in absorbed:
                    absorbed.append(marker)
                    changes.append("Note dropped by the quote check.")
        state["memory_absorbed"] = absorbed
        if state.get("help_requested_now"):
            _set_help_now(state, changes)
        for entry in state.get("last_recorded") or []:
            if not isinstance(entry, dict):
                continue
            outcome_id = str(entry.get("item_id") or "")
            name = _outcome_name(spec, outcome_id)
            if entry.get("what") == "own_words" and entry.get("result") == "counted" and _independent_shown(state, outcome_id):
                items = _clear_stuck(items, outcome_id, name, changes)
                help_row = state.get("last_help") if isinstance(state.get("last_help"), dict) else {}
                scored = int(state.get("scored_through_seq") or seq)
                if help_row and str(help_row.get("outcome_id") or "") == outcome_id and int(help_row.get("seq") or 0) < scored:
                    help_kind = str(help_row.get("kind") or "stuck")
                    incoming = normalize_item(
                        {
                            "kind": "what_works",
                            "text": _HELP_TEXT.get(help_kind, "A small hint helped."),
                            "source": "lesson",
                            "outcome_id": outcome_id,
                            "outcome": name,
                            "help_kind": help_kind,
                            "course_id": course_id,
                            "course": course_title,
                        }
                    )
                    if incoming:
                        items = _replace_singleton(items, incoming, changes, lesson_id=lesson_id)
                    state["last_help"] = None
        revealed = [str(item) for item in (state.get("revealed_now") or []) if str(item)]
        for outcome_id in revealed:
            name = _outcome_name(spec, outcome_id)
            incoming = normalize_item(
                {
                    "kind": "stuck",
                    "text": _stuck_sentence(name),
                    "source": "lesson",
                    "outcome_id": outcome_id,
                    "outcome": name,
                    "course_id": course_id,
                    "course": course_title,
                }
            )
            if incoming:
                items, action = upsert_item(items, incoming, lesson_id=lesson_id)
                if action:
                    changes.append(_action_line("stuck", action))
        seq = int(state.get("scored_through_seq") or seq)

    items, pruned = prune_short_term(items)
    changes.extend(pruned)
    _refresh_bind_flags(session, state, items)
    _log_turn(state, seq or int(state.get("child_turns") or 0), changes)
    save_lesson_items(session, items)
    _touch_long_term_from_lesson(db, session, items)
    db.flush()


def _touch_long_term_from_lesson(db: Session, session: KcSession, items: list[dict]) -> None:
    student = db.get(Student, session.student_id)
    if student is None or _test_child(db, student, session):
        return
    edu = db.get(StudentEducationalState, student.id)
    if edu is None:
        return
    kept = prune_long_term(long_term_items(edu))
    changed = False
    for item in items:
        match = next((held for held in kept if _same_item(held, item)), None)
        if match is None:
            continue
        match["strength"] = item.get("strength")
        match["status"] = item.get("status")
        match["text"] = item.get("text")
        match["last_reinforced"] = item.get("last_reinforced")
        ids = list(dict.fromkeys([*(match.get("lesson_ids") or []), *(item.get("lesson_ids") or []), str(session.id)]))
        match["lesson_ids"] = ids
        match["ready"] = _can_promote(match) if match.get("status") == "active" else False
        if item.get("status") == "cleared":
            match["status"] = "cleared"
            match["ready"] = False
        changed = True
    if changed:
        save_long_term(edu, prune_long_term(kept))


def _eligible_stuck(item: dict, course_id: str, current_ideas: list[str]) -> bool:
    tagged = str(item.get("course_id") or "")
    if not tagged or tagged == course_id:
        return True
    text = str(item.get("text") or "")
    outcome = str(item.get("outcome") or "")
    return any(_idea_named(text, idea) or _idea_named(outcome, idea) or _norm(text) == _norm(idea) for idea in current_ideas if idea)


def _line_for(item: dict) -> str:
    prefix = _PREFIX.get(str(item.get("kind") or ""), "")
    text = _plain(item.get("text"))
    if not prefix or not text:
        return ""
    return prefix + text


def _pick_best(items: list[dict]) -> dict | None:
    if not items:
        return None
    return max(items, key=lambda item: (int(item.get("strength") or 1), str(item.get("last_reinforced") or "")))


def build_packet(
    db: Session,
    student: Student,
    goal: KcGoal,
    node: KcNode | None = None,
    session: KcSession | None = None,
    state: dict | None = None,
    wonders: list[str] | None = None,
) -> dict:
    empty = {"lines": [], "dropped": [], "parent": "", "chars": 0}
    if _test_child(db, student, session):
        return empty
    edu = db.get(StudentEducationalState, student.id)
    long_term = prune_long_term(long_term_items(edu))
    if edu is not None and long_term != long_term_items(edu):
        save_long_term(edu, long_term)
    short = lesson_items(session) if session is not None else []
    state = state or {}
    spec = state.get("spec") if isinstance(state.get("spec"), dict) else {}
    current_ideas = [_outcome_name(spec, oid) for oid in _current_outcomes(state)]
    course_id = str(goal.id)

    def pool(kind: str, rows: list[dict]) -> list[dict]:
        picked = []
        for item in _ready_active(rows):
            if item.get("kind") != kind:
                continue
            if kind == "stuck" and not _eligible_stuck(item, course_id, current_ideas):
                continue
            picked.append(item)
        return picked

    reserved: list[tuple[str, dict, str]] = []
    want = _pick_best(pool("want", short)) or _pick_best(pool("want", long_term))
    stuck = _pick_best(pool("stuck", short)) or _pick_best(pool("stuck", long_term))
    if want:
        reserved.append(("want", want, "short" if want in short or any(_same_item(want, item) for item in short) else "long"))
    if stuck:
        reserved.append(("stuck", stuck, "short" if any(_same_item(stuck, item) for item in short) else "long"))

    fillers: list[dict] = []
    seen = {_norm(item.get("text")) + "|" + str(item.get("kind")) for _kind, item, _origin in reserved}

    def add_fillers(rows: list[dict]) -> None:
        ranked = sorted(
            [item for item in _ready_active(rows) if item.get("kind") in {"interest", "what_works", "self_view"}],
            key=lambda item: (int(item.get("strength") or 1), str(item.get("last_reinforced") or "")),
            reverse=True,
        )
        for item in ranked:
            key = _norm(item.get("text")) + "|" + str(item.get("kind"))
            if key in seen:
                continue
            seen.add(key)
            fillers.append(item)

    add_fillers(short)
    add_fillers(long_term)

    lines: list[str] = []
    origins: list[str] = []
    for _kind, item, origin in reserved:
        line = _line_for(item)
        if line and line not in lines:
            lines.append(line)
            origins.append(origin)
    for item in fillers:
        line = _line_for(item)
        if line and line not in lines:
            lines.append(line)
            origins.append(str(item.get("kind") or ""))
    wonder_line = ""
    saved = [str(text) for text in (wonders or []) if str(text).strip()]
    if saved:
        wonder_line = "The child once asked: " + _plain(saved[0])
        lines.append(wonder_line)

    dropped: list[str] = []

    def packet_size(rows: list[str]) -> int:
        return len("\n".join(rows))

    def drop_kind(kind_prefix: str) -> bool:
        for index, line in enumerate(list(lines)):
            if line.startswith(kind_prefix):
                dropped.append(lines.pop(index))
                return True
        return False

    while len(lines) > _PACKET_LINES or packet_size(lines) > _PACKET_CHARS:
        if wonder_line and wonder_line in lines:
            lines.remove(wonder_line)
            dropped.append(wonder_line)
            wonder_line = ""
            continue
        if drop_kind("Self view:"):
            continue
        if drop_kind("What works:"):
            continue
        if drop_kind("Interest:"):
            continue
        break

    parent = parent_guidance_line(db, student, goal)
    packet = {"lines": lines, "dropped": dropped, "parent": parent, "chars": packet_size(lines)}
    if session is not None and isinstance(session.item_state, dict):
        state_now = dict(session.item_state)
        state_now["memory_packet"] = lines
        state_now["memory_dropped"] = dropped
        state_now["memory_parent"] = parent
        session.item_state = state_now
        flag_modified(session, "item_state")
    del node
    return packet


def remember_lines(
    db: Session,
    student: Student,
    goal: KcGoal,
    node: KcNode | None = None,
    session: KcSession | None = None,
    state: dict | None = None,
    wonders: list[str] | None = None,
) -> list[str]:
    packet = build_packet(db, student, goal, node, session, state, wonders)
    lines = list(packet.get("lines") or [])
    parent = str(packet.get("parent") or "")
    if parent:
        lines.append(parent)
    return lines


def parent_guidance_line(db: Session, student: Student, goal: KcGoal) -> str:
    from app.parent_copilot import format_parent_locks_note

    if _test_child(db, student):
        return ""
    row = db.scalar(
        select(LearnerCourseState).where(
            LearnerCourseState.student_id == student.id,
            LearnerCourseState.goal_id == goal.id,
        )
    )
    line = format_parent_locks_note(row)
    return _plain(line) if line else ""


def learner_brief(db: Session, student: Student, goal: KcGoal, node: KcNode) -> str:
    return "\n".join(remember_lines(db, student, goal, node))


def _can_promote(item: dict) -> bool:
    if item.get("status") != "active":
        return False
    if item.get("kind") == "stuck" and item.get("status") == "cleared":
        return False
    child_said = item.get("source") == "child" and item.get("kind") in {"interest", "want", "stuck"}
    if child_said:
        return True
    return len(item.get("lesson_ids") or []) >= 2


def copy_durable_items(db: Session, session: KcSession) -> None:
    student = db.get(Student, session.student_id)
    if _test_child(db, student, session):
        return
    goal = db.get(KcGoal, session.goal_id)
    if goal is None or student is None:
        return
    items = lesson_items(session)
    edu = _edu(db, student.id)
    kept = prune_long_term(long_term_items(edu))
    lesson_id = str(session.id)
    for note in items:
        if note.get("status") != "active":
            continue
        if note.get("kind") == "stuck" and note.get("status") == "cleared":
            continue
        copy = dict(note)
        if lesson_id not in (copy.get("lesson_ids") or []):
            copy["lesson_ids"] = [*(copy.get("lesson_ids") or []), lesson_id]
        if copy.get("kind") in {"stuck", "want", "what_works"}:
            copy["course_id"] = copy.get("course_id") or str(goal.id)
            copy["course"] = copy.get("course") or (goal.title or "")
        if copy.get("kind") in {"interest", "self_view"}:
            copy["course_id"] = ""
            copy["course"] = ""
        match = next((held for held in kept if _same_item(held, copy)), None)
        if match is not None:
            ids = list(dict.fromkeys([*(match.get("lesson_ids") or []), *(copy.get("lesson_ids") or [])]))
            match["lesson_ids"] = ids
            match["text"] = copy.get("text") or match.get("text")
            match["strength"] = max(int(match.get("strength") or 1), int(copy.get("strength") or 1))
            match["last_reinforced"] = copy.get("last_reinforced") or match.get("last_reinforced")
            match["source"] = "child" if copy.get("source") == "child" or match.get("source") == "child" else match.get("source")
            match["ready"] = _can_promote(match)
            match["status"] = "active"
        else:
            incoming = dict(copy)
            incoming["ready"] = _can_promote(incoming)
            if incoming["ready"]:
                ready = _ready_active(kept)
                if len(ready) >= _LONG_TERM_CAP:
                    weak = [item for item in ready if int(item.get("strength") or 1) <= 1]
                    if not weak or int(incoming.get("strength") or 1) <= 1:
                        continue
                    victim = min(weak, key=lambda item: str(item.get("last_reinforced") or ""))
                    if int(victim.get("strength") or 1) >= 3:
                        continue
                    kept = [item for item in kept if item is not victim]
            kept.append(incoming)
    save_long_term(edu, prune_long_term(kept))
    db.flush()


def leave_unfinished_lessons(db: Session, student: Student, *, except_session_id: uuid.UUID | None = None) -> None:
    if _test_child(db, student):
        return
    rows = db.scalars(
        select(KcSession).where(
            KcSession.student_id == student.id,
            KcSession.status == "in_progress",
            KcSession.recipe == "item_walk",
        )
    )
    for session in rows:
        if except_session_id is not None and session.id == except_session_id:
            continue
        copy_durable_items(db, session)


def close_lesson_memory(db: Session, session: KcSession) -> list[dict]:
    student = db.get(Student, session.student_id)
    if _test_child(db, student, session):
        return []
    items, _changes = prune_short_term(lesson_items(session))
    save_lesson_items(session, items)
    copy_durable_items(db, session)
    edu = db.get(StudentEducationalState, session.student_id) if student is not None else None
    if edu is not None:
        save_long_term(edu, prune_long_term(long_term_items(edu)))
    kept = [
        {"kind": item.get("kind"), "text": item.get("text"), "label": _KIND_LABEL.get(str(item.get("kind") or ""), "")}
        for item in _active(items)
    ]
    state = dict(session.item_state or {})
    state["kept_from_lesson"] = kept
    session.item_state = state
    flag_modified(session, "item_state")
    db.flush()
    return kept


def course_summary_prompt(db: Session, student: Student, goal: KcGoal) -> dict:
    edu = db.get(StudentEducationalState, student.id)
    notes = [str(item.get("text") or "") for item in _ready_active(prune_long_term(long_term_items(edu))) if str(item.get("course_id") or "") in {"", str(goal.id)}]
    return {
        "system_prompt": "Write two short paragraphs. The first is for the child. The second is for the parent. Use no numbers.",
        "user_prompt": "Course: " + (goal.title or "") + "\nNotes:\n" + "\n".join(notes),
        "response_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["child", "parent"],
            "properties": {"child": {"type": "string"}, "parent": {"type": "string"}},
        },
        "temperature": 0.4,
    }


def store_course_summary(db: Session, student: Student, goal: KcGoal, child: str, parent: str) -> dict:
    if _test_child(db, student):
        return {"stored": False}
    row = _course_state(db, student.id, goal.id)
    summary = dict(row.course_summary or {})
    summary.pop("notes", None)
    summary["child"] = str(child or "").strip()
    summary["parent"] = str(parent or "").strip()
    row.course_summary = summary
    flag_modified(row, "course_summary")
    edu = db.get(StudentEducationalState, student.id)
    if edu is not None:
        save_long_term(edu, prune_long_term(long_term_items(edu)))
    db.flush()
    return {"stored": True}


def promote_notes(db: Session, student: Student, goal: KcGoal) -> None:
    del goal
    if _test_child(db, student):
        return
    edu = db.get(StudentEducationalState, student.id)
    if edu is None:
        return
    save_long_term(edu, prune_long_term(long_term_items(edu)))
    db.flush()


def list_notes(db: Session, student: Student) -> dict:
    if student.is_test:
        return {"notes": [], "suggestions": []}
    edu = db.get(StudentEducationalState, student.id)
    notes = []
    for item in _ready_active(prune_long_term(long_term_items(edu))):
        notes.append(
            {
                "id": str(item.get("id") or ""),
                "kind": item.get("kind"),
                "label": _KIND_LABEL.get(str(item.get("kind") or ""), ""),
                "text": item.get("text"),
                "source": item.get("source"),
                "last_reinforced": item.get("last_reinforced"),
                "course_title": item.get("course") or "",
            }
        )
    suggestions = []
    for item in notes:
        if item.get("kind") == "interest" and item.get("text"):
            suggestions.append(
                {
                    "id": item["id"],
                    "field": "interests",
                    "value": item["text"],
                    "reason": "Your tutor noticed this interest.",
                }
            )
    dismissed = []
    if edu is not None and isinstance(edu.skills, dict):
        dismissed = list(edu.skills.get("_dismissed_suggestions") or [])
    suggestions = [item for item in suggestions if item["id"] not in dismissed]
    return {"notes": notes, "suggestions": suggestions}


def delete_note(db: Session, student: Student, note_id: str) -> dict:
    if _test_child(db, student):
        return {"deleted": False}
    edu = db.get(StudentEducationalState, student.id)
    if edu is None:
        raise HTTPException(status_code=404, detail="That note is not saved.")
    memory = long_term_items(edu)
    match = next((item for item in memory if str(item.get("id") or "") == note_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail="That note is not saved.")
    kept = [item for item in memory if str(item.get("id") or "") != note_id and not _same_item(item, match)]
    save_long_term(edu, kept)
    sessions = db.scalars(
        select(KcSession).where(
            KcSession.student_id == student.id,
            KcSession.status == "in_progress",
        )
    )
    for session in sessions:
        items = [item for item in lesson_items(session) if str(item.get("id") or "") != note_id and not _same_item(item, match)]
        save_lesson_items(session, items)
    db.flush()
    return {"deleted": True}


def suggestions(db: Session, student: Student) -> list[dict]:
    return list_notes(db, student)["suggestions"]


def decide_suggestion(db: Session, student: Student, suggestion_id: str, action: str) -> dict:
    if action not in {"accept", "dismiss"}:
        raise HTTPException(status_code=422, detail="Accept or dismiss the suggestion.")
    listed = list_notes(db, student)
    match = next((item for item in listed["suggestions"] if item["id"] == suggestion_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail="That suggestion is not open.")
    if action == "dismiss" and not _test_child(db, student):
        edu = _edu(db, student.id)
        skills = dict(edu.skills or {})
        dismissed = list(skills.get("_dismissed_suggestions") or [])
        dismissed.append(suggestion_id)
        skills["_dismissed_suggestions"] = dismissed
        edu.skills = skills
        flag_modified(edu, "skills")
        db.flush()
    result = list_notes(db, student)
    if action == "accept":
        result["field"] = match["field"]
        result["value"] = match["value"]
    return result


def _debug_join(items: list[dict], empty: str = "None") -> str:
    if not items:
        return empty
    lines = []
    for item in items:
        bits = [str(item.get("text") or "")]
        bits.append(f"strength {item.get('strength')}")
        bits.append(str(item.get("status") or "active"))
        if item.get("outcome"):
            bits.append(str(item.get("outcome")))
        if item.get("source"):
            bits.append(str(item.get("source")))
        if item.get("ready") is False:
            bits.append("waiting for a second lesson")
        lines.append(" · ".join(bit for bit in bits if bit))
    return "\n".join(lines)


def debug_memory_rows(
    db: Session,
    student: Student | None,
    goal: KcGoal | None,
    node: KcNode | None,
    session: KcSession,
    state: dict,
) -> list[dict[str, str]]:
    from app.kc import _row

    if student is None or goal is None:
        return []
    profile = effective_child_profile(student)
    saved = ", ".join(
        piece
        for piece in [*(profile.get("interest_tags") or []), str(profile.get("interests") or "")]
        if str(piece).strip()
    ) or "None"
    items = lesson_items(session) if not _test_child(db, student, session) else []
    edu = db.get(StudentEducationalState, student.id)
    long_term = prune_long_term(long_term_items(edu))
    wonders = []
    if node is not None:
        from app.item_wonder import wonders_for_open

        wonders = [row["text"] for row in wonders_for_open(db, student, goal, node)]
    packet = build_packet(db, student, goal, node, session, state, wonders)
    remember = list(packet.get("lines") or [])
    if packet.get("parent"):
        remember.append(str(packet.get("parent")))
    depth_lines = []
    spec = state.get("spec") if isinstance(state.get("spec"), dict) else {}
    for goal_id, row in (state.get("goals") or {}).items():
        if isinstance(row, dict):
            name = _outcome_name(spec, str(goal_id))
            help_word = "with help" if row.get("depth_help") else "without help"
            depth_lines.append(f"{name}: {row.get('depth_shown') or row.get('level_shown') or 'none'} {help_word}")
    open_check = "None"
    if state.get("open_check_id"):
        check = (state.get("checks") or {}).get(state.get("open_check_id")) or {}
        open_check = str(check.get("question") or "A quick check is open.")
    rows = [
        _row("Saved interests", saved, "Memory"),
        _row("Noticed interests", _debug_join([item for item in items if item.get("kind") == "interest"]), "Memory"),
        _row("Wants to learn", _debug_join([item for item in items if item.get("kind") == "want"]), "Memory"),
        _row("Stuck areas", _debug_join([item for item in items if item.get("kind") == "stuck"]), "Memory"),
        _row("What works", _debug_join([item for item in items if item.get("kind") == "what_works"]), "Memory"),
        _row("Self view", _debug_join([item for item in items if item.get("kind") == "self_view"]), "Memory"),
        _row("Help now", "The child needs help now." if state.get("help_now") else "None", "Memory"),
        _row("Open check", open_check, "Memory"),
        _row("Saved questions", "\n".join(wonders) if wonders else "None", "Memory"),
        _row("Depth shown", "\n".join(depth_lines) if depth_lines else "None", "Memory"),
        _row("Short-term lesson memory", _debug_join(_active(items)), "Memory"),
        _row("Long-term student memory", _debug_join(_ready_active(long_term)), "Memory"),
        _row("What you remember", "\n".join(remember) if remember else "None", "Memory"),
        _row("Packet lines dropped", "\n".join(packet.get("dropped") or []) or "None", "Memory"),
        _row("From this lesson", _debug_join(_active(items)), "Memory"),
        _row("From long-term memory", _debug_join(_ready_active(long_term)), "Memory"),
    ]
    turns = [item for item in (state.get("memory_turns") or []) if isinstance(item, dict)]
    if not turns:
        rows.append(_row("Turn history", "None", "Memory"))
    for turn in turns:
        changes = [str(item) for item in (turn.get("changes") or []) if str(item)]
        rows.append(_row(f"Turn {turn.get('seq')}", "\n".join(changes) if changes else "No memory change.", "Memory"))
    return rows


def refresh_parent_priorities(db: Session, student: Student, goal: KcGoal, node: KcNode, state: dict) -> dict:
    overrides = priority_overrides(db, student, goal, node)
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    spec = state.get("spec") if isinstance(state.get("spec"), dict) else {}
    rows = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    for item in rows or []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        goal_id = str(item["id"])
        row = goals.get(goal_id)
        if not isinstance(row, dict):
            continue
        chosen = str(overrides.get(goal_id) or item.get("priority") or row.get("priority") or "core")
        row["priority"] = chosen if chosen in {"core", "stretch"} else "core"
    return state


def kept_from_lesson(session: KcSession) -> list[dict]:
    state = session.item_state if isinstance(session.item_state, dict) else {}
    rows = state.get("kept_from_lesson")
    if isinstance(rows, list) and rows:
        return [item for item in rows if isinstance(item, dict)]
    return [
        {"kind": item.get("kind"), "text": item.get("text"), "label": _KIND_LABEL.get(str(item.get("kind") or ""), "")}
        for item in _active(lesson_items(session))
    ]


def priority_overrides(db: Session, student: Student, goal: KcGoal, node: KcNode) -> dict:
    row = db.scalar(
        select(LearnerCourseState).where(
            LearnerCourseState.student_id == student.id,
            LearnerCourseState.goal_id == goal.id,
        )
    )
    locks = row.parent_policy_locks if row is not None and isinstance(row.parent_policy_locks, dict) else {}
    stored = locks.get("item_priority") if isinstance(locks.get("item_priority"), dict) else {}
    lesson = stored.get(str(node.id)) if isinstance(stored.get(str(node.id)), dict) else {}
    return {str(key): str(value) for key, value in lesson.items()}


def set_goal_priority(db: Session, student: Student, goal: KcGoal, node: KcNode, item_id: str, priority: str) -> list[dict]:
    if priority not in {"core", "stretch"}:
        raise HTTPException(status_code=422, detail="A goal is must-have or extra.")
    from app.item_spec import read_spec

    spec = read_spec(node.learning_spec if isinstance(node.learning_spec, dict) else {})
    items = [item for item in (spec.get("items") or spec.get("outcomes") or []) if isinstance(item, dict)]
    if not any(str(item.get("id") or "") == item_id for item in items):
        raise HTTPException(status_code=422, detail="That goal is not on this lesson.")
    overrides = priority_overrides(db, student, goal, node)
    overrides[item_id] = priority
    must = 0
    shown = []
    for item in items:
        chosen = overrides.get(str(item.get("id") or ""), str(item.get("priority") or "core"))
        if chosen == "core":
            must += 1
        shown.append({"id": item.get("id"), "text": item.get("child_text") or item.get("text"), "priority": chosen})
    if must < 1:
        raise HTTPException(status_code=422, detail="A lesson needs at least one must-have goal.")
    if _test_child(db, student):
        return shown
    row = _course_state(db, student.id, goal.id)
    locks = dict(row.parent_policy_locks or {})
    stored = dict(locks.get("item_priority") or {})
    stored[str(node.id)] = overrides
    locks["item_priority"] = stored
    row.parent_policy_locks = locks
    flag_modified(row, "parent_policy_locks")
    db.flush()
    return shown


fade_long_term = prune_long_term
