"""Courses a parent started from the parent portal: list, create, delete a draft, and save the builder shell.

There is no login, so created_by_parent_id is a label and a filter, not a lock.
The admin KC pages still list and edit these courses. Nothing here calls a model.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.kc import AUDIENCES, create_course, remove_kc_course, update_course
from app.models import KcGoal, KcSession
from app.parents import parent_or_404

PARENT_COURSE_TIER = "custom"
NOT_OWNER = "Only the parent who made this course can delete it."
NOT_OWNER_OPEN = "Only the parent who made this course can open it."
WAS_PUBLISHED = "This course has been published, so it cannot be deleted here."
CHILD_STARTED = "A child has started this course, so it cannot be deleted."
LIVE_COURSE = "This course is on the children's list. Changing it comes later."
PARENT_SHELL_KEY = "parent_shell"
BUILDER_STEPS = ("describe", "shape", "outline", "build", "review")
BUILDER_MODELS = (
    "gpt-4o-mini",
    "gpt-4o",
    "gpt-4.1-mini",
    "gpt-4.1",
    "gpt-6.1-sol",
    "gpt-6-luna",
    "~deepseek/deepseek-flash-latest",
)
DEFAULT_BUILDER_MODEL = "gpt-4.1"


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


class ParentBuilderIn(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=4000)
    audience: str = "9-11"
    kind: str = "mastery"
    minutes: int | None = None
    allowed_block_types: list[str] | None = None
    intake: dict | None = None
    step: str = "describe"
    model: str = DEFAULT_BUILDER_MODEL


class ParentBuilderOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    audience: str
    kind: str
    minutes: int | None
    allowed_block_types: list[str]
    intake: dict
    step: str
    model: str
    status: Literal["draft", "published"]
    published_at: datetime | None
    lesson_count: int
    updated_at: datetime
    editable: bool


def _shell(goal: KcGoal) -> dict:
    drafting = goal.drafting if isinstance(goal.drafting, dict) else {}
    shell = drafting.get(PARENT_SHELL_KEY)
    shell = shell if isinstance(shell, dict) else {}
    step = shell.get("step") if shell.get("step") in BUILDER_STEPS else "describe"
    model = shell.get("model") if shell.get("model") in BUILDER_MODELS else DEFAULT_BUILDER_MODEL
    return {"step": step, "model": model}


def _owned_course(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID) -> KcGoal:
    parent_or_404(db, parent_id)
    goal = db.get(KcGoal, course_id)
    if goal is None:
        raise HTTPException(status_code=404, detail="That course was not found.")
    if goal.created_by_parent_id != parent_id:
        raise HTTPException(status_code=403, detail=NOT_OWNER_OPEN)
    return goal


def _builder_out(goal: KcGoal) -> ParentBuilderOut:
    shell = _shell(goal)
    intake = goal.intake if isinstance(goal.intake, dict) else {}
    return ParentBuilderOut(
        id=goal.id,
        title=goal.title,
        description=goal.description or "",
        audience=goal.audience,
        kind=goal.kind,
        minutes=goal.minutes,
        allowed_block_types=list(goal.allowed_block_types or []),
        intake=intake,
        step=shell["step"],
        model=shell["model"],
        status="published" if goal.ready else "draft",
        published_at=goal.published_at,
        lesson_count=len(goal.target_kc_ids or []),
        updated_at=goal.updated_at,
        editable=not goal.ready,
    )


def parent_builder(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID) -> ParentBuilderOut:
    """The saved shell for one course. No model is called."""
    return _builder_out(_owned_course(db, parent_id, course_id))


def save_parent_builder(
    db: Session, parent_id: uuid.UUID, course_id: uuid.UUID, body: ParentBuilderIn
) -> ParentBuilderOut:
    """Store the shell. A live course is left as it is. No lesson is written and no model is called."""
    goal = _owned_course(db, parent_id, course_id)
    if goal.ready:
        raise HTTPException(status_code=409, detail=LIVE_COURSE)
    title = " ".join(body.title.split())
    if not title:
        raise HTTPException(status_code=422, detail="Name the course.")
    if body.step not in BUILDER_STEPS:
        raise HTTPException(status_code=422, detail="Step is describe, shape, outline, build, or review.")
    if body.model not in BUILDER_MODELS:
        raise HTTPException(status_code=422, detail="Pick a model from the menu.")
    fields: dict = {
        "title": title,
        "description": body.description,
        "audience": body.audience,
        "kind": body.kind,
        "minutes": body.minutes,
    }
    if body.intake is not None:
        fields["intake"] = body.intake
    if body.allowed_block_types is not None:
        fields["allowed_block_types"] = body.allowed_block_types
    update_course(db, goal, fields)
    drafting = dict(goal.drafting) if isinstance(goal.drafting, dict) else {}
    drafting[PARENT_SHELL_KEY] = {"step": body.step, "model": body.model}
    goal.drafting = drafting
    goal.updated_at = datetime.now(timezone.utc)
    db.flush()
    return _builder_out(goal)
