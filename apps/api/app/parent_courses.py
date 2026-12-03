"""Courses a parent started from the parent portal: list, create, and delete a draft.

There is no login, so created_by_parent_id is a label and a filter, not a lock.
The admin KC pages still list and edit these courses. Nothing here calls a model.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.kc import AUDIENCES, create_course, remove_kc_course
from app.models import KcGoal, KcSession
from app.parents import parent_or_404

PARENT_COURSE_TIER = "custom"
NOT_OWNER = "Only the parent who made this course can delete it."
WAS_PUBLISHED = "This course has been published, so it cannot be deleted here."
CHILD_STARTED = "A child has started this course, so it cannot be deleted."


class ParentCourseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=2000)
    audience: str = "9-11"


class ParentCourseOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    audience: str
    lesson_count: int
    status: Literal["draft", "published"]
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    can_delete: bool
    delete_blocked: str


def _started_course_ids(db: Session, goal_ids: list[uuid.UUID]) -> set[uuid.UUID]:
    """Courses with at least one tutor session, for any child."""
    if not goal_ids:
        return set()
    return set(db.scalars(select(KcSession.goal_id).where(KcSession.goal_id.in_(goal_ids)).distinct()))


def delete_blocked_reason(goal: KcGoal, parent_id: uuid.UUID, *, started: bool) -> str:
    """Why this parent cannot delete the course. Empty when they can."""
    if goal.created_by_parent_id != parent_id:
        return NOT_OWNER
    if goal.ready or goal.published_at is not None:
        return WAS_PUBLISHED
    if started:
        return CHILD_STARTED
    return ""


def _course_out(goal: KcGoal, parent_id: uuid.UUID, *, started: bool) -> ParentCourseOut:
    blocked = delete_blocked_reason(goal, parent_id, started=started)
    return ParentCourseOut(
        id=goal.id,
        title=goal.title,
        description=goal.description or "",
        audience=goal.audience,
        lesson_count=len(goal.target_kc_ids or []),
        status="published" if goal.ready else "draft",
        published_at=goal.published_at,
        created_at=goal.created_at,
        updated_at=goal.updated_at,
        can_delete=not blocked,
        delete_blocked=blocked,
    )


def list_parent_courses(db: Session, parent_id: uuid.UUID) -> list[ParentCourseOut]:
    """The parent's own courses. Drafts come first, newest save first, then published by title."""
    parent_or_404(db, parent_id)
    goals = list(db.scalars(select(KcGoal).where(KcGoal.created_by_parent_id == parent_id)))
    started = _started_course_ids(db, [goal.id for goal in goals])
    drafts = sorted((goal for goal in goals if not goal.ready), key=lambda goal: goal.updated_at, reverse=True)
    published = sorted((goal for goal in goals if goal.ready), key=lambda goal: (goal.title.lower(), goal.created_at))
    return [_course_out(goal, parent_id, started=goal.id in started) for goal in [*drafts, *published]]


def create_parent_course(db: Session, parent_id: uuid.UUID, body: ParentCourseCreate) -> ParentCourseOut:
    """Start an empty draft. It has no lessons and is not on any child's list."""
    parent = parent_or_404(db, parent_id)
    title = " ".join(body.title.split())
    if not title:
        raise HTTPException(status_code=422, detail="Name the course.")
    if body.audience not in AUDIENCES:
        raise HTTPException(status_code=422, detail="Ages are 6-8, 9-11, 12-14, or 15-17.")
    goal = create_course(
        db,
        title=title,
        description=body.description,
        audience=body.audience,
        kind="mastery",
        minutes=None,
        code=None,
    )
    goal.created_by_parent_id = parent.id
    goal.catalog_tier = PARENT_COURSE_TIER
    db.flush()
    return _course_out(goal, parent.id, started=False)


def delete_parent_draft(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID) -> None:
    """Delete a draft this parent made, that was never published and no child has started."""
    parent = parent_or_404(db, parent_id)
    goal = db.get(KcGoal, course_id)
    if goal is None:
        raise HTTPException(status_code=404, detail="That course was not found.")
    started = bool(_started_course_ids(db, [goal.id]))
    blocked = delete_blocked_reason(goal, parent.id, started=started)
    if blocked == NOT_OWNER:
        raise HTTPException(status_code=403, detail=blocked)
    if blocked:
        raise HTTPException(status_code=409, detail=blocked)
    remove_kc_course(db, goal)
