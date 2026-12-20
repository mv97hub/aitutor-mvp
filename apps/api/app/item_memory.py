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
from app.models import KcGoal, KcNode, KcSession, LearnerCourseState, Student, StudentEducationalState

_DIGIT = re.compile(r"\d")
_KINDS = {"interest", "wants_to_learn", "struggle", "what_works", "self_view"}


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


def learner_brief(db: Session, student: Student, goal: KcGoal, node: KcNode) -> str:
    """At most six lines, with no digits."""
    del node
    if _test_child(db, student):
        return ""
    lines: list[str] = []
    edu = db.get(StudentEducationalState, student.id)
    note = str(getattr(edu, "tutor_note", "") or "") if edu is not None else ""
    for line in note.splitlines():
        cleaned = _clean_line(line)
        if cleaned:
            lines.append(cleaned)
        if len(lines) >= 3:
            break
    memory = list(edu.learner_memory or []) if edu is not None else []
    course = db.scalar(
        select(LearnerCourseState).where(
            LearnerCourseState.student_id == student.id,
            LearnerCourseState.goal_id == goal.id,
        )
    )
    summary = course.course_summary if course is not None and isinstance(course.course_summary, dict) else {}
    notes = [item for item in [*(summary.get("notes") or []), *memory] if isinstance(item, dict)]
    for kind, prefix in (("what_works", "What works: "), ("interest", "Interest: "), ("wants_to_learn", "Wants to learn: ")):
        match = next((item for item in notes if item.get("kind") == kind and item.get("text")), None)
        if match:
            lines.append(_clean_line(prefix + str(match.get("text"))))
    kept = [line for line in lines if line][:6]
    return "\n".join(kept)


def _session_notes(session: KcSession) -> list[dict]:
    model = session.learner_model if isinstance(session.learner_model, dict) else {}
    notes = []
    for index, item in enumerate(model.get("notes") or [], start=1):
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or "")
        text = str(item.get("text") or "").strip()
        if kind not in _KINDS or not text:
            continue
        notes.append(
            {
                "id": str(item.get("id") or f"n{index}"),
                "kind": kind,
                "text": text[:240],
                "quote": str(item.get("quote") or ""),
                "source": str(item.get("source") or "tutor"),
                "count": int(item.get("count") or 1),
                "session_id": str(session.id),
                "seen_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    return notes[:12]


def close_lesson_memory(db: Session, session: KcSession) -> None:
    student = db.get(Student, session.student_id)
    if _test_child(db, student, session):
        return
    goal = db.get(KcGoal, session.goal_id)
    if goal is None or student is None:
        return
    row = _course_state(db, student.id, goal.id)
    summary = dict(row.course_summary or {})
    existing = [item for item in (summary.get("notes") or []) if isinstance(item, dict)]
    by_text = {str(item.get("text") or "").strip().lower(): item for item in existing}
    for note in _session_notes(session):
        key = note["text"].strip().lower()
        if key in by_text:
            by_text[key]["count"] = int(by_text[key].get("count") or 1) + 1
            sessions = list(by_text[key].get("sessions") or [])
            if note["session_id"] not in sessions:
                sessions.append(note["session_id"])
            by_text[key]["sessions"] = sessions
            by_text[key]["seen_at"] = note["seen_at"]
        else:
            note["sessions"] = [note["session_id"]]
            existing.append(note)
            by_text[key] = note
    summary["notes"] = existing[-20:]
    row.course_summary = summary
    flag_modified(row, "course_summary")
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
    memory = [item for item in (edu.learner_memory or []) if isinstance(item, dict)]
    cutoff = datetime.now(timezone.utc) - timedelta(days=180)
    kept = []
    for item in memory:
        seen = str(item.get("last_seen") or item.get("seen_at") or "")
        try:
            when = datetime.fromisoformat(seen)
        except ValueError:
            when = datetime.now(timezone.utc)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        if when >= cutoff:
            kept.append(item)
    by_text = {str(item.get("text") or "").strip().lower(): item for item in kept}
    for note in summary.get("notes") or []:
        if not isinstance(note, dict):
            continue
        sessions = note.get("sessions") or []
        direct = str(note.get("source") or "") == "child"
        if len(sessions) < 2 and not direct:
            continue
        key = str(note.get("text") or "").strip().lower()
        if not key:
            continue
        if key in by_text:
            by_text[key]["last_seen"] = datetime.now(timezone.utc).isoformat()
            by_text[key]["seen"] = int(by_text[key].get("seen") or 1) + 1
        else:
            kept.append(
                {
                    "id": str(note.get("id") or uuid.uuid4()),
                    "kind": note.get("kind"),
                    "text": note.get("text"),
                    "source": note.get("source") or "tutor",
                    "seen": 1,
                    "first_seen": note.get("seen_at"),
                    "last_seen": datetime.now(timezone.utc).isoformat(),
                    "course_title": goal.title,
                }
            )
    edu.learner_memory = kept[:20]
    flag_modified(edu, "learner_memory")
    db.flush()


def list_notes(db: Session, student: Student) -> dict:
    if student.is_test:
        return {"notes": [], "suggestions": []}
    edu = db.get(StudentEducationalState, student.id)
    notes = []
    for item in (edu.learner_memory or []) if edu is not None else []:
        if isinstance(item, dict):
            notes.append(
                {
                    "id": str(item.get("id") or ""),
                    "kind": item.get("kind"),
                    "text": item.get("text"),
                    "source": item.get("source"),
                    "seen": item.get("seen") or 1,
                    "first_seen": item.get("first_seen"),
                    "last_seen": item.get("last_seen"),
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
