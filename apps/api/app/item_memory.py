"""Learner notes for goals lessons. Test children are never written."""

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

_DIGIT = re.compile(r"\d")
_SPACE = re.compile(r"\s+")
_KINDS = {"interest", "wants_to_learn", "struggle", "what_works", "self_view"}
_STATUSES = {"active", "fading", "cleared", "discarded"}
_SOURCES = {"child", "lesson", "tutor"}
_LESSON_CAP = 12
_LONG_TERM_CAP = 20
_REMEMBER_CAP = 8
_PREFIX = {
    "interest": "Interest: ",
    "wants_to_learn": "Wants to learn: ",
    "struggle": "Stuck on: ",
    "what_works": "What works: ",
    "self_view": "Self view: ",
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


def _clean_line(text: str) -> str:
    return _DIGIT.sub("", " ".join(str(text or "").split())).strip()


def _norm(text: object) -> str:
    return _SPACE.sub(" ", str(text or "")).strip().casefold()


def _plain(text: object) -> str:
    return " ".join(str(text or "").split()).strip()[:240]


def normalize_item(raw: object, *, session_id: str = "") -> dict | None:
    if not isinstance(raw, dict):
        return None
    kind = str(raw.get("kind") or "")
    text = _plain(raw.get("text"))
    if kind not in _KINDS or not text:
        return None
    source = str(raw.get("source") or "tutor")
    if source not in _SOURCES:
        source = "tutor" if source != "child" else "child"
    status = str(raw.get("status") or "active")
    if status not in _STATUSES:
        status = "active"
    strength = raw.get("strength")
    if not isinstance(strength, int):
        if raw.get("count") or raw.get("seen"):
            strength = int(raw.get("count") or raw.get("seen") or 1)
        else:
            strength = _start_strength(kind, source)
    strength = max(0, min(5, strength))
    sessions = [str(item) for item in (raw.get("sessions") or []) if str(item)]
    if session_id and session_id not in sessions:
        sessions.append(session_id)
    seen = str(raw.get("last_reinforced") or raw.get("last_seen") or raw.get("seen_at") or _iso())
    first = str(raw.get("first_seen") or seen)
    return {
        "id": str(raw.get("id") or uuid.uuid4()),
        "kind": kind,
        "text": text,
        "quote": str(raw.get("quote") or ""),
        "source": source,
        "strength": strength,
        "status": status,
        "first_seen": first,
        "last_reinforced": seen,
        "last_seen": seen,
        "seen_at": seen,
        "count": int(raw.get("count") or strength or 1),
        "seen": int(raw.get("seen") or strength or 1),
        "sessions": sessions,
        "session_id": str(raw.get("session_id") or session_id),
        "course_id": str(raw.get("course_id") or ""),
        "course_title": str(raw.get("course_title") or ""),
        "outcome_id": str(raw.get("outcome_id") or ""),
        "outcome": str(raw.get("outcome") or ""),
        "reason": str(raw.get("reason") or ""),
        "faded_90": bool(raw.get("faded_90")),
    }


def _same_item(left: dict, right: dict) -> bool:
    if left.get("kind") != right.get("kind"):
        return False
    left_outcome = str(left.get("outcome_id") or "")
    right_outcome = str(right.get("outcome_id") or "")
    if left_outcome and right_outcome and left_outcome == right_outcome:
        return True
    return _norm(left.get("text")) == _norm(right.get("text"))


def _start_strength(kind: str, source: str) -> int:
    if source == "child" and kind in {"interest", "wants_to_learn"}:
        return 2
    return 1


def upsert_item(items: list[dict], incoming: dict, *, now: str | None = None) -> tuple[list[dict], str]:
    """Keep one item. Strengthen a repeat. Reopen a cleared stuck area at strength 2."""
    stamp = now or _iso()
    held = [item for item in items if isinstance(item, dict)]
    match = next((item for item in held if item.get("status") != "discarded" and _same_item(item, incoming)), None)
    if match is None:
        if len([item for item in held if item.get("status") != "discarded"]) >= _LESSON_CAP:
            return held, ""
        created = dict(incoming)
        created["id"] = str(created.get("id") or uuid.uuid4())
        created["strength"] = int(created.get("strength") or _start_strength(str(created.get("kind") or ""), str(created.get("source") or "tutor")))
        created["status"] = "active"
        created["first_seen"] = str(created.get("first_seen") or stamp)
        created["last_reinforced"] = stamp
        created["last_seen"] = stamp
        created["seen_at"] = stamp
        held.append(created)
        return held, "new"
    if match.get("status") == "cleared" and incoming.get("kind") == "struggle":
        match["status"] = "active"
        match["strength"] = 2
        match["text"] = incoming.get("text") or match.get("text")
        match["reason"] = incoming.get("reason") or match.get("reason")
        match["last_reinforced"] = stamp
        match["last_seen"] = stamp
        match["seen_at"] = stamp
        return held, "reopened"
    clearer = _plain(incoming.get("text"))
    if clearer and len(clearer) > len(str(match.get("text") or "")):
        match["text"] = clearer
    if incoming.get("quote"):
        match["quote"] = incoming.get("quote")
    if incoming.get("source") == "child":
        match["source"] = "child"
    if incoming.get("outcome_id") and not match.get("outcome_id"):
        match["outcome_id"] = incoming.get("outcome_id")
        match["outcome"] = incoming.get("outcome") or match.get("outcome")
    if incoming.get("reason"):
        match["reason"] = incoming.get("reason")
    match["status"] = "active"
    match["strength"] = min(5, int(match.get("strength") or 1) + 1)
    match["count"] = int(match.get("count") or 1) + 1
    match["last_reinforced"] = stamp
    match["last_seen"] = stamp
    match["seen_at"] = stamp
    match["faded_90"] = False
    sessions = list(match.get("sessions") or [])
    for session_id in incoming.get("sessions") or []:
        if session_id and session_id not in sessions:
            sessions.append(session_id)
    match["sessions"] = sessions
    return held, "strengthened"


def _lesson_model(session: KcSession) -> dict:
    model = dict(session.learner_model or {}) if isinstance(session.learner_model, dict) else {}
    items = []
    for raw in model.get("items") or model.get("notes") or []:
        item = normalize_item(raw, session_id=str(session.id))
        if item is not None:
            items.append(item)
    model["version"] = 2
    model["items"] = items
    model["notes"] = items
    model.setdefault("help_now", None)
    model.setdefault("turns", [])
    model.setdefault("absorbed", [])
    model.setdefault("last_help", "")
    return model


def _save_lesson_model(session: KcSession, model: dict) -> None:
    items = [item for item in (model.get("items") or []) if isinstance(item, dict)]
    model["items"] = items
    model["notes"] = items
    session.learner_model = model
    flag_modified(session, "learner_model")


def _course_items(row: LearnerCourseState | None) -> list[dict]:
    summary = row.course_summary if row is not None and isinstance(row.course_summary, dict) else {}
    items = []
    for raw in summary.get("notes") or []:
        item = normalize_item(raw)
        if item is not None and item.get("status") != "discarded":
            items.append(item)
    return items


def _save_course_items(row: LearnerCourseState, items: list[dict]) -> None:
    summary = dict(row.course_summary or {})
    summary["notes"] = items[-20:]
    row.course_summary = summary
    flag_modified(row, "course_summary")


def fade_long_term(items: list[dict], *, now: datetime | None = None) -> list[dict]:
    stamp = now or _now()
    kept = []
    for raw in items:
        item = normalize_item(raw)
        if item is None or item.get("status") == "discarded":
            continue
        age = stamp - _parse_time(item.get("last_reinforced"))
        if age >= timedelta(days=180):
            continue
        if age >= timedelta(days=90) and not item.get("faded_90"):
            item["strength"] = max(0, int(item.get("strength") or 1) - 1)
            item["faded_90"] = True
            if item["strength"] <= 0:
                continue
            item["status"] = "fading"
        kept.append(item)
    return kept


def _trim_long_term(items: list[dict], incoming: dict | None = None) -> list[dict]:
    held = [item for item in items if item.get("status") != "discarded"]
    if incoming is not None and not any(_same_item(item, incoming) for item in held):
        if len(held) < _LONG_TERM_CAP:
            held.append(incoming)
        else:
            fading = [item for item in held if item.get("status") == "fading"]
            weak = [item for item in held if int(item.get("strength") or 1) <= 1]
            drop = None
            if fading:
                drop = min(fading, key=lambda item: (int(item.get("strength") or 1), str(item.get("last_reinforced") or "")))
            elif weak and int(incoming.get("strength") or 1) > 1:
                drop = min(weak, key=lambda item: str(item.get("last_reinforced") or ""))
            elif weak and all(int(item.get("strength") or 1) <= 3 for item in held):
                drop = min(weak, key=lambda item: str(item.get("last_reinforced") or ""))
            if drop is not None:
                held = [item for item in held if item is not drop]
                held.append(incoming)
    if len(held) > _LONG_TERM_CAP:
        held = sorted(held, key=lambda item: (int(item.get("strength") or 1), str(item.get("last_reinforced") or "")))
        while len(held) > _LONG_TERM_CAP:
            victim = next((item for item in held if int(item.get("strength") or 1) < 4), None)
            if victim is None:
                break
            held.remove(victim)
        held = held[-_LONG_TERM_CAP:]
    return held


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


def _log_turn(model: dict, seq: int, changes: list[str]) -> None:
    if not changes:
        changes = ["No memory change."]
    turns = [item for item in (model.get("turns") or []) if isinstance(item, dict)]
    existing = next((item for item in turns if int(item.get("seq") or 0) == seq), None)
    if existing is None:
        turns.append({"seq": seq, "changes": changes})
    else:
        held = [str(item) for item in (existing.get("changes") or []) if str(item) and item != "No memory change."]
        for change in changes:
            if change not in held:
                held.append(change)
        existing["changes"] = held or ["No memory change."]
    model["turns"] = turns


def _set_help_now(model: dict, text: str, changes: list[str]) -> None:
    current = model.get("help_now") if isinstance(model.get("help_now"), dict) else None
    if current and current.get("text") == text:
        return
    model["help_now"] = {"text": text, "status": "active"}
    changes.append("Help turned on.")


def _clear_help_now(model: dict, changes: list[str]) -> None:
    if model.get("help_now"):
        model["help_now"] = None
        changes.append("Help cleared.")


def _clear_stuck(model: dict, outcome_id: str, changes: list[str]) -> None:
    for item in model.get("items") or []:
        if item.get("kind") != "struggle" or item.get("status") in {"cleared", "discarded"}:
            continue
        held_outcome = str(item.get("outcome_id") or "")
        if outcome_id and held_outcome and held_outcome != outcome_id:
            continue
        if outcome_id and not held_outcome:
            continue
        item["status"] = "cleared"
        changes.append("Stuck area cleared.")


def _independent_shown(state: dict, outcome_id: str) -> bool:
    row = (state.get("goals") or {}).get(outcome_id) if isinstance(state.get("goals"), dict) else None
    if not isinstance(row, dict):
        return False
    evidence = row.get("evidence") if isinstance(row.get("evidence"), dict) else {}
    return any(str(evidence.get(kind) or "") == "independent" for kind in ("check", "own_words", "new_case"))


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
    model = _lesson_model(session)
    changes: list[str] = []
    seq = int(state.get("child_turns") or state.get("scored_through_seq") or 0)
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    current = _current_outcomes(state)

    if phase == "turn":
        intent = str(state.get("last_intent") or "")
        if intent in {"example", "again", "stuck"}:
            model["last_help"] = intent
        if intent == "stuck" or (
            state.get("open_check_id")
            and any(isinstance(goals.get(goal_id), dict) and goals[goal_id].get("help_latch") for goal_id in current)
        ):
            _set_help_now(model, "The child needs a small hint on the current question.", changes)
        elif intent != "stuck" and not state.get("open_check_id"):
            _clear_help_now(model, changes)
        last_recorded = [item for item in (state.get("last_recorded") or []) if isinstance(item, dict)]
        answered = any(item.get("what") == "check" for item in last_recorded)
        if answered:
            _clear_help_now(model, changes)
        for entry in last_recorded:
            outcome_id = str(entry.get("item_id") or "")
            row = goals.get(outcome_id) if isinstance(goals.get(outcome_id), dict) else {}
            name = _outcome_name(spec, outcome_id)
            if entry.get("what") == "check" and entry.get("result") == "rejected" and int(row.get("misses") or 0) >= 2:
                incoming = normalize_item(
                    {
                        "kind": "struggle",
                        "text": f"The child is stuck on {name}.",
                        "source": "lesson",
                        "outcome_id": outcome_id,
                        "outcome": name,
                        "reason": "misses",
                        "sessions": [str(session.id)],
                    }
                )
                if incoming:
                    model["items"], action = upsert_item(model["items"], incoming)
                    if action:
                        changes.append("Stuck area kept." if action == "new" else "Stuck area strengthened.")
            if entry.get("what") == "check" and entry.get("result") == "counted" and _independent_shown(state, outcome_id):
                before = len(changes)
                _clear_stuck(model, outcome_id, changes)
                if model.get("last_help") and len(changes) == before:
                    pass
                if model.get("last_help"):
                    help_text = {
                        "example": "An example helped.",
                        "again": "Another explanation helped.",
                        "stuck": "A small hint helped.",
                    }.get(str(model.get("last_help") or ""), "A small hint helped.")
                    incoming = normalize_item(
                        {
                            "kind": "what_works",
                            "text": help_text,
                            "source": "lesson",
                            "outcome_id": outcome_id,
                            "outcome": name,
                            "reason": "help_then_answer",
                            "sessions": [str(session.id)],
                        }
                    )
                    if incoming:
                        model["items"], action = upsert_item(model["items"], incoming)
                        if action:
                            changes.append("What works kept." if action == "new" else "What works strengthened.")
                    model["last_help"] = ""
        checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
        latest = None
        for check in checks.values():
            if isinstance(check, dict) and check.get("answered_seq"):
                if latest is None or int(check.get("answered_seq") or 0) >= int(latest.get("answered_seq") or 0):
                    latest = check
        if isinstance(latest, dict):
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
                        "reason": "sureness",
                        "sessions": [str(session.id)],
                    }
                )
                if incoming:
                    model["items"], action = upsert_item(model["items"], incoming)
                    if action:
                        changes.append("Self view kept." if action == "new" else "Self view strengthened.")
            model["last_sureness"] = sureness
            model["last_check_right"] = correct

    if phase == "decision":
        absorbed = [str(item) for item in (model.get("absorbed") or [])]
        for raw in state.get("learner_notes") or []:
            if not isinstance(raw, dict):
                continue
            key = f"{raw.get('seq')}|{raw.get('kind')}|{_norm(raw.get('text'))}|{raw.get('outcome_id') or ''}"
            if key in absorbed:
                continue
            absorbed.append(key)
            incoming = normalize_item(
                {
                    **raw,
                    "source": raw.get("source") or ("child" if raw.get("quote") else "lesson"),
                    "sessions": [str(session.id)],
                    "course_id": str(session.goal_id),
                },
                session_id=str(session.id),
            )
            if incoming is None:
                continue
            model["items"], action = upsert_item(model["items"], incoming)
            if action == "new":
                changes.append(f"{incoming['kind']} kept.")
            elif action:
                changes.append(f"{incoming['kind']} strengthened.")
        model["absorbed"] = absorbed[-40:]
        for dropped in state.get("dropped_notes") or []:
            if isinstance(dropped, dict):
                marker = f"dropped|{dropped.get('seq')}|{_norm(dropped.get('quote'))}"
                if marker not in absorbed:
                    absorbed.append(marker)
                    changes.append("Note dropped by the quote check.")
        model["absorbed"] = absorbed[-40:]
        if state.get("help_requested_now"):
            _set_help_now(model, "The child needs a small hint on the current question.", changes)
        for entry in state.get("last_recorded") or []:
            if not isinstance(entry, dict):
                continue
            outcome_id = str(entry.get("item_id") or "")
            if entry.get("what") == "own_words" and entry.get("result") == "counted" and _independent_shown(state, outcome_id):
                _clear_stuck(model, outcome_id, changes)
                if model.get("last_help"):
                    help_text = {
                        "example": "An example helped.",
                        "again": "Another explanation helped.",
                        "stuck": "A small hint helped.",
                    }.get(str(model.get("last_help") or ""), "A small hint helped.")
                    incoming = normalize_item(
                        {
                            "kind": "what_works",
                            "text": help_text,
                            "source": "lesson",
                            "outcome_id": outcome_id,
                            "outcome": _outcome_name(spec, outcome_id),
                            "sessions": [str(session.id)],
                        }
                    )
                    if incoming:
                        model["items"], action = upsert_item(model["items"], incoming)
                        if action:
                            changes.append("What works kept." if action == "new" else "What works strengthened.")
                    model["last_help"] = ""
        revealed = [str(item) for item in (state.get("revealed_now") or []) if str(item)]
        for outcome_id in revealed:
            name = _outcome_name(spec, outcome_id)
            incoming = normalize_item(
                {
                    "kind": "struggle",
                    "text": f"The child is stuck on {name}.",
                    "source": "lesson",
                    "outcome_id": outcome_id,
                    "outcome": name,
                    "reason": "reveal",
                    "sessions": [str(session.id)],
                }
            )
            if incoming:
                model["items"], action = upsert_item(model["items"], incoming)
                if action:
                    changes.append("Stuck area kept." if action == "new" else "Stuck area strengthened.")
        seq = int(state.get("scored_through_seq") or seq)

    _log_turn(model, seq or int(state.get("child_turns") or 0), changes)
    _save_lesson_model(session, model)
    _sync_course_from_lesson(db, session, model)
    db.flush()


def _sync_course_from_lesson(db: Session, session: KcSession, model: dict) -> None:
    student = db.get(Student, session.student_id)
    goal = db.get(KcGoal, session.goal_id)
    if student is None or goal is None or _test_child(db, student, session):
        return
    row = db.scalar(
        select(LearnerCourseState).where(
            LearnerCourseState.student_id == student.id,
            LearnerCourseState.goal_id == goal.id,
        )
    )
    if row is None:
        return
    course = _course_items(row)
    changed = False
    for item in model.get("items") or []:
        match = next((held for held in course if _same_item(held, item)), None)
        if match is None:
            continue
        match["strength"] = item.get("strength")
        match["status"] = item.get("status")
        match["text"] = item.get("text")
        match["last_reinforced"] = item.get("last_reinforced")
        changed = True
    if changed:
        _save_course_items(row, course)


def _active_items(items: list[dict]) -> list[dict]:
    return [item for item in items if item.get("status") == "active" and int(item.get("strength") or 0) > 0]


def remember_lines(
    db: Session,
    student: Student,
    goal: KcGoal,
    node: KcNode | None = None,
    session: KcSession | None = None,
    state: dict | None = None,
    wonders: list[str] | None = None,
) -> list[str]:
    del node
    if _test_child(db, student, session):
        return []
    edu = db.get(StudentEducationalState, student.id)
    long_term = fade_long_term(list(edu.learner_memory or []) if edu is not None else [])
    if edu is not None and long_term != list(edu.learner_memory or []):
        edu.learner_memory = long_term
        flag_modified(edu, "learner_memory")
    course_row = db.scalar(
        select(LearnerCourseState).where(
            LearnerCourseState.student_id == student.id,
            LearnerCourseState.goal_id == goal.id,
        )
    )
    course = _course_items(course_row)
    lesson = []
    help_now = None
    if session is not None:
        model = _lesson_model(session)
        lesson = list(model.get("items") or [])
        help_now = model.get("help_now") if isinstance(model.get("help_now"), dict) else None
    state = state or {}
    current = set(_current_outcomes(state))
    picked: list[tuple[int, int, str, str]] = []
    seen: set[str] = set()

    def add(priority: int, item: dict, origin: str) -> None:
        if item.get("status") != "active":
            return
        key = f"{item.get('kind')}|{_norm(item.get('text'))}|{item.get('outcome_id') or ''}"
        if key in seen:
            return
        prefix = _PREFIX.get(str(item.get("kind") or ""), "")
        line = _clean_line(prefix + str(item.get("text") or ""))
        if not line or not prefix:
            return
        seen.add(key)
        picked.append((priority, -int(item.get("strength") or 1), origin, line))

    for item in [*lesson, *course, *long_term]:
        if item.get("kind") == "struggle" and str(item.get("outcome_id") or "") in current:
            add(0, item, "stuck-now")
    if help_now and help_now.get("text"):
        line = _clean_line("Help now: " + str(help_now.get("text")))
        if line:
            picked.append((1, 0, "lesson", line))
            seen.add("help_now")
    for item in [*lesson, *course, *long_term]:
        kind = str(item.get("kind") or "")
        priority = {"what_works": 2, "self_view": 3, "interest": 4, "wants_to_learn": 5, "struggle": 6}.get(kind, 7)
        add(priority, item, "memory")
    for text in (wonders or [])[:2]:
        line = _clean_line("The child once asked: " + str(text))
        if line:
            picked.append((5, 0, "wonder", line))
    picked.sort(key=lambda row: (row[0], row[1]))
    lines = []
    for _priority, _strength, _origin, line in picked:
        if line not in lines:
            lines.append(line)
        if len(lines) >= _REMEMBER_CAP:
            break
    return lines


def learner_brief(db: Session, student: Student, goal: KcGoal, node: KcNode) -> str:
    """At most eight lines, with no digits."""
    return "\n".join(remember_lines(db, student, goal, node))


def _session_notes(session: KcSession) -> list[dict]:
    return _lesson_model(session).get("items") or []


def close_lesson_memory(db: Session, session: KcSession) -> None:
    student = db.get(Student, session.student_id)
    if _test_child(db, student, session):
        return
    goal = db.get(KcGoal, session.goal_id)
    if goal is None or student is None:
        return
    model = _lesson_model(session)
    row = _course_state(db, student.id, goal.id)
    course = _course_items(row)
    reinforced = {_norm(item.get("text")) + "|" + str(item.get("kind")) + "|" + str(item.get("outcome_id") or "") for item in model.get("items") or [] if item.get("status") == "active"}
    faded_course = []
    changes = []
    for item in course:
        key = _norm(item.get("text")) + "|" + str(item.get("kind")) + "|" + str(item.get("outcome_id") or "")
        if item.get("status") == "cleared":
            continue
        if key not in reinforced:
            item["strength"] = max(0, int(item.get("strength") or 1) - 1)
            if item["strength"] <= 0:
                changes.append("Course item discarded.")
                continue
            if item["strength"] == 1:
                item["status"] = "fading"
                changes.append("Course item started fading.")
        faded_course.append(item)
    course = faded_course
    for note in model.get("items") or []:
        if note.get("status") in {"cleared", "discarded"}:
            continue
        if note.get("status") == "active" and int(note.get("strength") or 1) == 1 and str(session.id) not in (note.get("sessions") or [str(session.id)]):
            note["status"] = "fading"
        match = next((item for item in course if _same_item(item, note)), None)
        sessions = list(dict.fromkeys([*(note.get("sessions") or []), str(session.id)]))
        if match is None:
            copy = dict(note)
            copy["sessions"] = sessions
            copy["course_id"] = str(goal.id)
            copy["course_title"] = goal.title or ""
            course.append(copy)
        else:
            match["text"] = note.get("text") or match.get("text")
            match["strength"] = max(int(match.get("strength") or 1), int(note.get("strength") or 1))
            match["status"] = note.get("status") or match.get("status")
            match["source"] = "child" if note.get("source") == "child" or match.get("source") == "child" else match.get("source")
            match["last_reinforced"] = note.get("last_reinforced") or match.get("last_reinforced")
            match["sessions"] = list(dict.fromkeys([*(match.get("sessions") or []), *sessions]))
            match["course_title"] = goal.title or match.get("course_title") or ""
    _save_course_items(row, course)
    if changes:
        _log_turn(model, int((session.item_state or {}).get("scored_through_seq") or 0), changes)
        _save_lesson_model(session, model)
    db.flush()


def course_summary_prompt(db: Session, student: Student, goal: KcGoal) -> dict:
    row = db.scalar(
        select(LearnerCourseState).where(
            LearnerCourseState.student_id == student.id,
            LearnerCourseState.goal_id == goal.id,
        )
    )
    summary = row.course_summary if row is not None and isinstance(row.course_summary, dict) else {}
    notes = [str(item.get("text") or "") for item in (summary.get("notes") or []) if isinstance(item, dict)]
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
    summary["child"] = str(child or "").strip()
    summary["parent"] = str(parent or "").strip()
    row.course_summary = summary
    flag_modified(row, "course_summary")
    promote_notes(db, student, goal)
    db.flush()
    return {"stored": True}


def promote_notes(db: Session, student: Student, goal: KcGoal) -> None:
    if _test_child(db, student):
        return
    row = db.scalar(
        select(LearnerCourseState).where(
            LearnerCourseState.student_id == student.id,
            LearnerCourseState.goal_id == goal.id,
        )
    )
    if row is None:
        return
    summary = row.course_summary if isinstance(row.course_summary, dict) else {}
    edu = _edu(db, student.id)
    kept = fade_long_term([item for item in (edu.learner_memory or []) if isinstance(item, dict)])
    for note in summary.get("notes") or []:
        item = normalize_item(note)
        if item is None or item.get("status") in {"cleared", "discarded", "fading"}:
            continue
        sessions = item.get("sessions") or []
        child_said = item.get("source") == "child" and item.get("kind") in {"interest", "wants_to_learn"}
        if len(sessions) < 2 and not child_said:
            continue
        match = next((held for held in kept if _same_item(held, item)), None)
        if match is not None:
            kept, _action = upsert_item(kept, item)
        else:
            incoming = dict(item)
            incoming["course_title"] = goal.title or incoming.get("course_title") or ""
            incoming["last_seen"] = _iso()
            incoming["last_reinforced"] = incoming.get("last_reinforced") or _iso()
            kept = _trim_long_term(kept, incoming)
    edu.learner_memory = _trim_long_term(kept)[:_LONG_TERM_CAP]
    flag_modified(edu, "learner_memory")
    db.flush()


def list_notes(db: Session, student: Student) -> dict:
    if student.is_test:
        return {"notes": [], "suggestions": []}
    edu = db.get(StudentEducationalState, student.id)
    notes = []
    for raw in (edu.learner_memory or []) if edu is not None else []:
        item = normalize_item(raw)
        if item is None or item.get("status") == "discarded":
            continue
        notes.append(
            {
                "id": str(item.get("id") or ""),
                "kind": item.get("kind"),
                "text": item.get("text"),
                "source": item.get("source"),
                "seen": item.get("seen") or item.get("strength") or 1,
                "first_seen": item.get("first_seen"),
                "last_seen": item.get("last_seen") or item.get("last_reinforced"),
                "course_title": item.get("course_title") or "",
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
    dismissed = set((edu.learner_memory and []) or [])
    del dismissed
    summary_dismissed = []
    if edu is not None and isinstance(edu.skills, dict):
        summary_dismissed = list(edu.skills.get("_dismissed_suggestions") or [])
    suggestions = [item for item in suggestions if item["id"] not in summary_dismissed]
    return {"notes": notes, "suggestions": suggestions}


def delete_note(db: Session, student: Student, note_id: str) -> dict:
    if _test_child(db, student):
        return {"deleted": False}
    edu = db.get(StudentEducationalState, student.id)
    if edu is None:
        raise HTTPException(status_code=404, detail="That note is not saved.")
    memory = [item for item in (edu.learner_memory or []) if isinstance(item, dict)]
    kept = [item for item in memory if str(item.get("id") or "") != note_id]
    if len(kept) == len(memory):
        raise HTTPException(status_code=404, detail="That note is not saved.")
    edu.learner_memory = kept
    flag_modified(edu, "learner_memory")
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
        if item.get("reason"):
            bits.append(str(item.get("reason")))
        if item.get("source"):
            bits.append(str(item.get("source")))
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
    model = _lesson_model(session) if not _test_child(db, student, session) else {"items": [], "turns": [], "help_now": None}
    items = list(model.get("items") or [])
    edu = db.get(StudentEducationalState, student.id)
    long_term = [normalize_item(item) for item in ((edu.learner_memory or []) if edu is not None else [])]
    long_term = [item for item in long_term if item is not None]
    course_row = db.scalar(
        select(LearnerCourseState).where(
            LearnerCourseState.student_id == student.id,
            LearnerCourseState.goal_id == goal.id,
        )
    )
    course = _course_items(course_row)
    wonders = []
    if node is not None:
        from app.item_wonder import wonders_for_open

        wonders = [row["text"] for row in wonders_for_open(db, student, goal, node)]
    remember = remember_lines(db, student, goal, node, session, state, wonders)
    depth_lines = []
    spec = state.get("spec") if isinstance(state.get("spec"), dict) else {}
    for goal_id, row in (state.get("goals") or {}).items():
        if isinstance(row, dict):
            name = _outcome_name(spec, str(goal_id))
            help_word = "with help" if row.get("depth_help") else "without help"
            depth_lines.append(f"{name}: {row.get('depth_shown') or row.get('level_shown') or 'none'} {help_word}")
    help_now = model.get("help_now") if isinstance(model.get("help_now"), dict) else None
    open_check = "None"
    if state.get("open_check_id"):
        check = (state.get("checks") or {}).get(state.get("open_check_id")) or {}
        open_check = str(check.get("question") or "A quick check is open.")
    self_view = [item for item in items if item.get("kind") == "self_view"]
    self_extra = _debug_join(self_view)
    if model.get("last_sureness"):
        self_extra = (self_extra + "\n" if self_extra != "None" else "") + (
            f"Latest sureness: {model.get('last_sureness')}. Last check right: {'yes' if model.get('last_check_right') else 'no'}."
        )
    rows = [
        _row("Saved interests", saved, "Memory"),
        _row("Noticed interests", _debug_join([item for item in items if item.get("kind") == "interest"]), "Memory"),
        _row("Wants to learn", _debug_join([item for item in items if item.get("kind") == "wants_to_learn"]), "Memory"),
        _row("Stuck areas", _debug_join([item for item in items if item.get("kind") == "struggle"]), "Memory"),
        _row("What works", _debug_join([item for item in items if item.get("kind") == "what_works"]), "Memory"),
        _row("Self view", self_extra, "Memory"),
        _row("Help now", (help_now or {}).get("text") or "None", "Memory"),
        _row("Open check", open_check, "Memory"),
        _row("Saved questions", "\n".join(wonders) if wonders else "None", "Memory"),
        _row("Depth shown", "\n".join(depth_lines) if depth_lines else "None", "Memory"),
        _row("From long-term memory", _debug_join(_active_items(long_term)), "Memory"),
        _row("From this course", _debug_join(_active_items(course)), "Memory"),
        _row("From this lesson", _debug_join(_active_items(items)), "Memory"),
        _row("What you remember", "\n".join(remember) if remember else "None", "Memory"),
    ]
    turns = [item for item in (model.get("turns") or []) if isinstance(item, dict)]
    if not turns:
        rows.append(_row("Turn history", "None", "Memory"))
    for turn in turns:
        changes = [str(item) for item in (turn.get("changes") or []) if str(item)]
        rows.append(_row(f"Turn {turn.get('seq')}", "\n".join(changes) if changes else "No memory change.", "Memory"))
    return rows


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
