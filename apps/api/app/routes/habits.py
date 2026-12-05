"""Learner Habit Engine API routes (DFA-10)."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.habit_engine import (
    claim_sleep_chest,
    get_habit_summary,
    repair_rhythm_streak,
    unlock_workshop_item,
)
from app.models import Student

router = APIRouter()


class OptionalTimeIn(BaseModel):
    now_iso: str | None = None


class WorkshopUnlockIn(BaseModel):
    item_id: str


def _student_or_404(db: Session, student_id: uuid.UUID) -> Student:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="That learner was not found.")
    return student


def _parse_now(now_iso: str | None) -> datetime | None:
    if not now_iso:
        return None
    try:
        return datetime.fromisoformat(now_iso.replace("Z", "+00:00"))
    except ValueError:
        return None


@router.get("/kc/tutor/learners/{student_id}/habits")
def get_learner_habits(student_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    student = _student_or_404(db, student_id)
    res = get_habit_summary(db, student)
    db.commit()
    return res


@router.post("/kc/tutor/learners/{student_id}/habits/repair")
def post_learner_habit_repair(
    student_id: uuid.UUID,
    body: OptionalTimeIn | None = None,
    db: Session = Depends(get_db),
) -> dict:
    student = _student_or_404(db, student_id)
    res = repair_rhythm_streak(db, student=student, now=_parse_now(body.now_iso if body else None))
    db.commit()
    return res


@router.post("/kc/tutor/learners/{student_id}/habits/chests/{chest_id}/claim")
def post_claim_sleep_chest(
    student_id: uuid.UUID,
    chest_id: uuid.UUID,
    body: OptionalTimeIn | None = None,
    db: Session = Depends(get_db),
) -> dict:
    student = _student_or_404(db, student_id)
    res = claim_sleep_chest(db, student=student, chest_id=chest_id, now=_parse_now(body.now_iso if body else None))
    db.commit()
    return res


@router.post("/kc/tutor/learners/{student_id}/habits/workshop/unlock")
def post_unlock_workshop_item(
    student_id: uuid.UUID,
    body: WorkshopUnlockIn,
    db: Session = Depends(get_db),
) -> dict:
    student = _student_or_404(db, student_id)
    res = unlock_workshop_item(db, student=student, item_id=body.item_id)
    db.commit()
    return res
