"""Wonder Jar storage. Curiosity is never scored."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import KcGoal, KcNode, KcSession, LearnerCuriosityNode, Student

_PLACEHOLDER_QUESTIONS = {
    "i have a question",
    "i have a new question",
    "i'm curious",
    "im curious",
    "i wonder",
    "curious",
    "question",
}


def clean_question(text: object) -> str:
    return " ".join(str(text or "").split())


def is_placeholder_question(text: object) -> bool:
    cleaned = clean_question(text)
    if not cleaned:
        return True
    folded = cleaned.casefold().rstrip(".!?…")
    if folded in _PLACEHOLDER_QUESTIONS:
        return True
    return folded.startswith("i have a question") and "?" not in cleaned and len(folded) < 28


def is_real_child_question(text: object) -> bool:
    cleaned = clean_question(text)
    if len(cleaned) < 8 or is_placeholder_question(cleaned):
        return False
    return True


def looks_like_child_question(text: object) -> bool:
    cleaned = clean_question(text)
    if not is_real_child_question(cleaned):
        return False
    folded = cleaned.casefold()
    if "?" in cleaned:
        return True
    return folded.startswith(
        (
            "i wonder",
            "why ",
            "how ",
            "what if",
            "who ",
            "when ",
            "where ",
            "can ",
            "could ",
            "do ",
            "does ",
            "did ",
            "is ",
            "are ",
        )
    )


def _out(row: LearnerCuriosityNode) -> dict:
    return {
        "id": str(row.id),
        "text": row.text,
        "source": row.source,
        "status": row.status,
        "kc_id": str(row.kc_id) if row.kc_id else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def save_wonder(
    db: Session,
    student: Student,
    goal: KcGoal,
    *,
    text: str,
    source: str,
    node: KcNode | None = None,
    session: KcSession | None = None,
) -> dict | None:
    cleaned = clean_question(text)
    if not cleaned or source not in {"child", "tutor"}:
        raise HTTPException(status_code=422, detail="Write the question to save.")
    if source == "child" and not is_real_child_question(cleaned):
        raise HTTPException(status_code=422, detail="Write the question to save.")
    if student.is_test:
        return None
    row = LearnerCuriosityNode(
        student_id=student.id,
        goal_id=goal.id,
        kc_id=None if node is None else node.id,
        session_id=None if session is None else session.id,
        text=cleaned,
        source=source,
        status="saved",
    )
    db.add(row)
    db.flush()
    return _out(row)


def list_wonders(db: Session, student_id: uuid.UUID, course_id: uuid.UUID) -> list[dict]:
    rows = db.scalars(
        select(LearnerCuriosityNode)
        .where(LearnerCuriosityNode.student_id == student_id, LearnerCuriosityNode.goal_id == course_id)
        .order_by(LearnerCuriosityNode.created_at)
    )
    return [_out(row) for row in rows if is_real_child_question(row.text)]


def set_status(db: Session, wonder_id: uuid.UUID, status: str) -> dict:
    if status not in {"saved", "explored", "dismissed"}:
        raise HTTPException(status_code=422, detail="A wonder is saved, explored, or dismissed.")
    row = db.get(LearnerCuriosityNode, wonder_id)
    if row is None:
        raise HTTPException(status_code=404, detail="That wonder is not saved.")
    row.status = status
    if status == "explored":
        row.explored_at = datetime.now(timezone.utc)
    db.flush()
    return _out(row)


def wonders_for_open(db: Session, student: Student, goal: KcGoal, node: KcNode) -> list[dict]:
    rows = db.scalars(
        select(LearnerCuriosityNode)
        .where(
            LearnerCuriosityNode.student_id == student.id,
            LearnerCuriosityNode.goal_id == goal.id,
            LearnerCuriosityNode.status == "saved",
            LearnerCuriosityNode.kc_id != node.id,
        )
        .order_by(LearnerCuriosityNode.created_at.desc())
    )
    return [_out(row) for row in rows if is_real_child_question(row.text)][:2]
