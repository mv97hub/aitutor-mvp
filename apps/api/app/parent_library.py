"""The parent Course Library: every ready course, and one course's contents.

There is no login. The parent id in the URL is the only gate. This module
does not call a model. The finish percent counts runs, and it skips a test
child's runs. A rating is one parent's stars, and the average skips nobody
who rated.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Float, Numeric, case, cast, func, nulls_last, or_, select
from sqlalchemy.orm import Session

from app.kc import AUDIENCES, load_targets
from app.models import KcCourseRating, KcCourseRun, KcGoal, KcNode, KcSession, Parent, ParentStudent, Student
from app.parents import parent_or_404

PAGE_SIZE = 50
KINDER_NAME = "Kinder Computers"
NO_STARTS = "No one has started this yet."
RATE_AFTER_START = "You can rate this after one of your children starts it."
COMMENT_LIMIT = 280
SORTS = ("title", "newest", "finished", "rating")
MAKERS = ("parents", "kinder")
MIN_RATINGS = (4,)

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

# One pass for every course that has a rating. The mean is already one decimal.
_RATING_COUNTS = (
    select(
        KcCourseRating.goal_id.label("goal_id"),
        func.round(cast(func.avg(KcCourseRating.stars), Numeric), 1).label("average"),
        func.count().label("count"),
    )
    .group_by(KcCourseRating.goal_id)
    .subquery()
)


class LibraryRow(BaseModel):
    id: uuid.UUID
    title: str
    audience: str
    lesson_count: int
    maker_name: str
    yours: bool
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
    title: str = ""


class LibraryLesson(BaseModel):
    id: uuid.UUID
    code: str
    title: str
    lesson_type: str
    activities: list[LibraryActivity]


class LibraryUnit(BaseModel):
    title: str
    lessons: list[LibraryLesson]


class LibraryComment(BaseModel):
    parent_name: str
    stars: int
    comment: str
    updated_at: datetime


class LibraryMyRating(BaseModel):
    stars: int
    comment: str


class LibraryRatingIn(BaseModel):
    stars: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=COMMENT_LIMIT)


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
    can_rate: bool = False
    my_rating: LibraryMyRating | None = None
    comments: list[LibraryComment] = Field(default_factory=list)


def _like(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _maker_name(goal: KcGoal, parent_name: str | None) -> str:
    if goal.created_by_parent_id is None or not parent_name:
        return KINDER_NAME
    return parent_name


def _lesson(node: KcNode) -> LibraryLesson:
    spec = node.mastery_spec if isinstance(node.mastery_spec, dict) else {}
    learning = node.learning_spec if isinstance(getattr(node, "learning_spec", None), dict) else {}
    activities: list[LibraryActivity] = []
    outcomes = learning.get("outcomes") if isinstance(learning.get("outcomes"), list) else []
    for index, item in enumerate(outcomes, start=1):
        if not isinstance(item, dict):
            continue
        ident = str(item.get("id") or "").strip() or f"outcome-{index}"
        title = str(item.get("text") or "").strip()
        activities.append(LibraryActivity(id=ident, type="outcome", title=title))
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


def _one_decimal(value: object) -> float:
    number = value if isinstance(value, Decimal) else Decimal(str(value))
    return float(number.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def _rating_pair(average: object, count: object) -> tuple[float | None, int | None]:
    total = int(count or 0)
    if total <= 0 or average is None:
        return None, None
    return _one_decimal(average), total


def _rating_totals(db: Session, goal_id: uuid.UUID) -> tuple[float | None, int | None]:
    """The mean of the current stars, to one decimal, and how many parents."""
    average, count = db.execute(
        select(func.round(cast(func.avg(KcCourseRating.stars), Numeric), 1), func.count()).where(
            KcCourseRating.goal_id == goal_id
        )
    ).one()
    return _rating_pair(average, count)


def _may_rate(db: Session, parent_id: uuid.UUID, goal_id: uuid.UUID) -> bool:
    """A linked child who is not a test child has a run or a session for this course."""
    run_exists = (
        select(KcCourseRun.id)
        .where(KcCourseRun.goal_id == goal_id, KcCourseRun.student_id == ParentStudent.student_id)
        .exists()
    )
    session_exists = (
        select(KcSession.id)
        .where(KcSession.goal_id == goal_id, KcSession.student_id == ParentStudent.student_id)
        .exists()
    )
    found = db.scalar(
        select(ParentStudent.id)
        .join(Student, Student.id == ParentStudent.student_id)
        .where(
            ParentStudent.parent_id == parent_id,
            Student.is_test.is_(False),
            or_(run_exists, session_exists),
        )
        .limit(1)
    )
    return found is not None


def _comments(db: Session, goal_id: uuid.UUID, parent_id: uuid.UUID) -> list[LibraryComment]:
    """Other parents' names, stars, and comments. This parent's row stays in the edit box."""
    rows = db.execute(
        select(Parent.name, KcCourseRating.stars, KcCourseRating.comment, KcCourseRating.updated_at)
        .join(Parent, Parent.id == KcCourseRating.parent_id)
        .where(KcCourseRating.goal_id == goal_id, KcCourseRating.parent_id != parent_id)
        .order_by(KcCourseRating.updated_at.desc(), Parent.name.asc())
    ).all()
    return [
        LibraryComment(parent_name=name, stars=int(stars), comment=comment or "", updated_at=updated)
        for name, stars, comment, updated in rows
    ]


def _my_rating(db: Session, goal_id: uuid.UUID, parent_id: uuid.UUID) -> LibraryMyRating | None:
    row = db.scalar(
        select(KcCourseRating).where(
            KcCourseRating.goal_id == goal_id, KcCourseRating.parent_id == parent_id
        )
    )
    if row is None:
        return None
    return LibraryMyRating(stars=row.stars, comment=row.comment or "")


def _ready_query():
    return (
        select(
            KcGoal,
            Parent.name,
            func.coalesce(_RUN_COUNTS.c.starts, 0),
            func.coalesce(_RUN_COUNTS.c.finished, 0),
            _RATING_COUNTS.c.average,
            func.coalesce(_RATING_COUNTS.c.count, 0),
        )
        .outerjoin(Parent, Parent.id == KcGoal.created_by_parent_id)
        .outerjoin(_RUN_COUNTS, _RUN_COUNTS.c.goal_id == KcGoal.id)
        .outerjoin(_RATING_COUNTS, _RATING_COUNTS.c.goal_id == KcGoal.id)
        .where(KcGoal.ready.is_(True))
    )


def _apply_filters(stmt, *, q: str, audiences: list[str], maker: str, min_rating: int):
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
    if min_rating:
        stmt = stmt.where(_RATING_COUNTS.c.average >= min_rating)
    return stmt


def _checked(
    audiences: list[str], maker: str, sort: str, page: int, min_rating: int
) -> tuple[list[str], str, str, int]:
    bands = [item.strip() for item in audiences if item and item.strip()]
    for band in bands:
        if band not in AUDIENCES:
            raise HTTPException(status_code=422, detail="Ages are 6-8, 9-11, 12-14, 15-17, or 18+.")
    who = maker.strip()
    if who and who not in MAKERS:
        raise HTTPException(status_code=422, detail="Made by is parents or kinder.")
    order = (sort or "title").strip() or "title"
    if order not in SORTS:
        raise HTTPException(
            status_code=422, detail="Order is A to Z, Newest, Most often finished, or Rating."
        )
    floor = int(min_rating or 0)
    if floor not in (0, *MIN_RATINGS):
        raise HTTPException(status_code=422, detail="Minimum rating is 4 and up.")
    if page < 1:
        raise HTTPException(status_code=422, detail="Page starts at 1.")
    return bands, who, order, floor


def list_library(
    db: Session,
    parent_id: uuid.UUID,
    *,
    q: str = "",
    audiences: list[str] | None = None,
    maker: str = "",
    sort: str = "title",
    page: int = 1,
    min_rating: int = 0,
) -> LibraryPage:
    """Ready courses, 50 to a page. A draft is not here."""
    parent = parent_or_404(db, parent_id)
    bands, who, order, floor = _checked(list(audiences or []), maker, sort, page, min_rating)
    stmt = _apply_filters(_ready_query(), q=q, audiences=bands, maker=who, min_rating=floor)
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
    elif order == "rating":
        # Nobody has rated it sorts last. A dash is not zero stars.
        stmt = stmt.order_by(nulls_last(_RATING_COUNTS.c.average.desc()), KcGoal.title.asc(), KcGoal.id.asc())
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
            rating_average=shown_average,
            rating_count=shown_count,
            starts=int(starts or 0),
            finished=int(finished or 0),
        )
        for goal, name, starts, finished, average, count in rows
        for shown_average, shown_count in [_rating_pair(average, count)]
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
    rating_average, rating_count = _rating_totals(db, goal.id)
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
        rating_average=rating_average,
        rating_count=rating_count,
        can_rate=_may_rate(db, parent.id, goal.id),
        my_rating=_my_rating(db, goal.id, parent.id),
        comments=_comments(db, goal.id, parent.id),
    )


def save_library_rating(
    db: Session, parent_id: uuid.UUID, course_id: uuid.UUID, stars: int, comment: str
) -> LibraryDetail:
    """Insert or replace this parent's stars and comment. A child must have started it."""
    parent_or_404(db, parent_id)
    goal = db.get(KcGoal, course_id)
    if goal is None or not goal.ready:
        raise HTTPException(status_code=404, detail="That course was not found.")
    if not _may_rate(db, parent_id, goal.id):
        raise HTTPException(status_code=403, detail=RATE_AFTER_START)
    text = comment.strip()
    if len(text) > COMMENT_LIMIT:
        raise HTTPException(status_code=422, detail="A comment can be at most 280 characters.")
    row = db.scalar(
        select(KcCourseRating).where(
            KcCourseRating.goal_id == goal.id, KcCourseRating.parent_id == parent_id
        )
    )
    if row is None:
        db.add(KcCourseRating(goal_id=goal.id, parent_id=parent_id, stars=stars, comment=text))
    else:
        row.stars = stars
        row.comment = text
        row.updated_at = datetime.now(timezone.utc)
    db.flush()
    return library_course(db, parent_id, course_id)
