"""The parent Course Library: every ready course, and one course's contents.

There is no login. The parent id in the URL is the only gate. This module
does not call a model. Ratings stay empty until that slice. The finish
percent counts runs, and it skips a test child's runs.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import Float, case, cast, func, nulls_last, or_, select
from sqlalchemy.orm import Session

from app.kc import AUDIENCES, load_targets
from app.models import KcCourseRun, KcGoal, KcNode, Parent, Student
from app.parents import parent_or_404

PAGE_SIZE = 50
KINDER_NAME = "Kinder Computers"
NO_STARTS = "No one has started this yet."
SORTS = ("title", "newest", "finished")
MAKERS = ("parents", "kinder")

# One pass for every ready course. A test child's run is not in the number.
_RUN_COUNTS = (
    select(
        KcCourseRun.goal_id.label("goal_id"),
        func.count().label("starts"),
        func.count(KcCourseRun.completed_at).label("finished"),
    )
    .select_from(KcCourseRun)
    .join(Student, Student.id == KcCourseRun.student_id)
    .where(Student.is_test.is_(False))
    .group_by(KcCourseRun.goal_id)
    .subquery()
)


class LibraryRow(BaseModel):
    id: uuid.UUID
    title: str
    audience: str
    lesson_count: int
    maker_name: str
    yours: bool
    # Empty until the rating slice fills them in.
    rating_average: float | None = None
    rating_count: int | None = None
    starts: int = 0
    finished: int = 0


class LibraryPage(BaseModel):
    total: int
    page: int
    page_size: int
    courses: list[LibraryRow]


class LibraryActivity(BaseModel):
    id: str
    type: str


class LibraryLesson(BaseModel):
    id: uuid.UUID
    code: str
    title: str
    lesson_type: str
    activities: list[LibraryActivity]


class LibraryUnit(BaseModel):
    title: str
    lessons: list[LibraryLesson]


class LibraryDetail(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    audience: str
    lesson_count: int
    published_at: datetime | None
    maker_name: str
    included: bool
    yours: bool
    units: list[LibraryUnit]
    starts: int
    finished: int = 0
    completion_sentence: str
    rating_average: float | None = None
    rating_count: int | None = None


def _like(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _maker_name(goal: KcGoal, parent_name: str | None) -> str:
    if goal.created_by_parent_id is None or not parent_name:
        return KINDER_NAME
    return parent_name


def _lesson(node: KcNode) -> LibraryLesson:
    spec = node.mastery_spec if isinstance(node.mastery_spec, dict) else {}
    activities: list[LibraryActivity] = []
    blocks = node.blocks if isinstance(node.blocks, list) else []
    for index, block in enumerate(blocks, start=1):
        if not isinstance(block, dict):
            continue
        kind = str(block.get("type") or "").strip()
        if not kind:
            continue
        ident = str(block.get("id") or "").strip() or f"activity-{index}"
        activities.append(LibraryActivity(id=ident, type=kind))
    return LibraryLesson(
        id=node.id,
        code=node.code,
        title=node.title,
        lesson_type=str(spec.get("archetype") or "").strip(),
        activities=activities,
    )


def _units(goal: KcGoal, nodes: list[KcNode]) -> list[LibraryUnit]:
    """Lessons stay in target order. A blueprint unit title groups the ones it names."""
    lessons = [_lesson(node) for node in nodes]
    blueprint = goal.blueprint if isinstance(goal.blueprint, dict) else {}
    raw_units = blueprint.get("units")
    if not isinstance(raw_units, list) or not raw_units:
        return [LibraryUnit(title="", lessons=lessons)]
    code_unit: dict[str, str] = {}
    for unit in raw_units:
        if not isinstance(unit, dict):
            continue
        title = str(unit.get("title") or "").strip()
        components = unit.get("components")
        if not isinstance(components, list):
            continue
        for item in components:
            if not isinstance(item, dict):
                continue
            code = str(item.get("code") or "").strip()
            if code and code not in code_unit:
                code_unit[code] = title
    if not code_unit:
        return [LibraryUnit(title="", lessons=lessons)]
    groups: list[tuple[str, list[LibraryLesson]]] = []
    for lesson in lessons:
        title = code_unit.get(lesson.code, "")
        if groups and groups[-1][0] == title:
            groups[-1][1].append(lesson)
        else:
            groups.append((title, [lesson]))
    return [LibraryUnit(title=title, lessons=rows) for title, rows in groups]


def _run_totals(db: Session, goal_id: uuid.UUID) -> tuple[int, int]:
    """Starts and finished starts. A test child's run does not count."""
    row = db.execute(
        select(func.count(), func.count(KcCourseRun.completed_at))
        .select_from(KcCourseRun)
        .join(Student, Student.id == KcCourseRun.student_id)
        .where(KcCourseRun.goal_id == goal_id, Student.is_test.is_(False))
    ).one()
    return int(row[0] or 0), int(row[1] or 0)


def completion_sentence(starts: int, finished: int | None) -> str:
    """What the course page says. A handful of starts stays a count, not a percent."""
    if starts <= 0:
        return NO_STARTS
    if finished is None:
        return ""
    if starts < 10:
        noun = "start" if starts == 1 else "starts"
        return f"{finished} of {starts} {noun} finished"
    percent = (finished * 100 + starts // 2) // starts
    return f"{percent}% of starts finished"


def _ready_query():
    return (
        select(
            KcGoal,
            Parent.name,
            func.coalesce(_RUN_COUNTS.c.starts, 0),
            func.coalesce(_RUN_COUNTS.c.finished, 0),
        )
        .outerjoin(Parent, Parent.id == KcGoal.created_by_parent_id)
        .outerjoin(_RUN_COUNTS, _RUN_COUNTS.c.goal_id == KcGoal.id)
        .where(KcGoal.ready.is_(True))
    )


def _apply_filters(stmt, *, q: str, audiences: list[str], maker: str):
    text = " ".join(q.split())
    if text:
        needle = _like(text)
        matched = [
            KcGoal.title.ilike(needle, escape="\\"),
            KcGoal.description.ilike(needle, escape="\\"),
            Parent.name.ilike(needle, escape="\\"),
        ]
        if text.casefold() in KINDER_NAME.casefold():
            matched.append(KcGoal.created_by_parent_id.is_(None))
        stmt = stmt.where(or_(*matched))
    if audiences:
        stmt = stmt.where(KcGoal.audience.in_(audiences))
    if maker == "parents":
        stmt = stmt.where(KcGoal.created_by_parent_id.is_not(None))
    elif maker == "kinder":
        stmt = stmt.where(KcGoal.created_by_parent_id.is_(None))
    return stmt


def _checked(audiences: list[str], maker: str, sort: str, page: int) -> tuple[list[str], str, str]:
    bands = [item.strip() for item in audiences if item and item.strip()]
    for band in bands:
        if band not in AUDIENCES:
            raise HTTPException(status_code=422, detail="Ages are 6-8, 9-11, 12-14, or 15-17.")
    who = maker.strip()
    if who and who not in MAKERS:
        raise HTTPException(status_code=422, detail="Made by is parents or kinder.")
    order = (sort or "title").strip() or "title"
    if order not in SORTS:
        raise HTTPException(status_code=422, detail="Order is A to Z, Newest, or Most often finished.")
    if page < 1:
        raise HTTPException(status_code=422, detail="Page starts at 1.")
    return bands, who, order


def list_library(
    db: Session,
    parent_id: uuid.UUID,
    *,
    q: str = "",
    audiences: list[str] | None = None,
    maker: str = "",
    sort: str = "title",
    page: int = 1,
) -> LibraryPage:
    """Ready courses, 50 to a page. A draft is not here. Rating stays empty."""
    parent = parent_or_404(db, parent_id)
    bands, who, order = _checked(list(audiences or []), maker, sort, page)
    stmt = _apply_filters(_ready_query(), q=q, audiences=bands, maker=who)
    total = int(db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0)
    if order == "newest":
        stmt = stmt.order_by(nulls_last(KcGoal.published_at.desc()), KcGoal.title.asc(), KcGoal.id.asc())
    elif order == "finished":
        # No starts sort last. A dash is not zero percent.
        ratio = case(
            (_RUN_COUNTS.c.starts > 0, cast(_RUN_COUNTS.c.finished, Float) / _RUN_COUNTS.c.starts),
            else_=None,
        )
        stmt = stmt.order_by(nulls_last(ratio.desc()), KcGoal.title.asc(), KcGoal.id.asc())
    else:
        stmt = stmt.order_by(KcGoal.title.asc(), KcGoal.id.asc())
    rows = db.execute(stmt.offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)).all()
    courses = [
        LibraryRow(
            id=goal.id,
            title=goal.title,
            audience=goal.audience,
            lesson_count=len(goal.target_kc_ids or []),
            maker_name=_maker_name(goal, name),
            yours=goal.created_by_parent_id == parent.id,
            starts=int(starts or 0),
            finished=int(finished or 0),
        )
        for goal, name, starts, finished in rows
    ]
    return LibraryPage(total=total, page=page, page_size=PAGE_SIZE, courses=courses)


def library_course(db: Session, parent_id: uuid.UUID, course_id: uuid.UUID) -> LibraryDetail:
    """One ready course. A missing course and a course that is not ready are both a 404."""
    parent = parent_or_404(db, parent_id)
    goal = db.get(KcGoal, course_id)
    if goal is None or not goal.ready:
        raise HTTPException(status_code=404, detail="That course was not found.")
    maker = None
    if goal.created_by_parent_id is not None:
        maker = db.get(Parent, goal.created_by_parent_id)
    name = maker.name if maker is not None else None
    starts, finished = _run_totals(db, goal.id)
    return LibraryDetail(
        id=goal.id,
        title=goal.title,
        description=goal.description or "",
        audience=goal.audience,
        lesson_count=len(goal.target_kc_ids or []),
        published_at=goal.published_at,
        maker_name=_maker_name(goal, name),
        included=goal.created_by_parent_id is None or maker is None,
        yours=goal.created_by_parent_id == parent.id,
        units=_units(goal, load_targets(db, goal)),
        starts=starts,
        finished=finished,
        completion_sentence=completion_sentence(starts, finished),
    )
