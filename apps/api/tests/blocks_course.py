"""Create a blocks course for tests of existing block lessons.

The public create route only makes learning-goals courses. Import and this
helper still write lesson_format blocks so those courses can be opened.
"""

from app.database import SessionLocal
from app.kc import course_out, create_course


class CourseBody(dict):
    """A course payload that still answers like the old create response."""

    status_code = 200
    text = ""

    def json(self) -> dict:
        return dict(self)


def make_blocks_course(
    *,
    title: str,
    description: str = "",
    audience: str = "12-14",
    kind: str = "mastery",
    minutes: int | None = None,
    code: str | None = None,
    allowed_block_types: list[str] | None = None,
    intake: dict | None = None,
) -> dict:
    db = SessionLocal()
    try:
        goal = create_course(
            db,
            title=title,
            description=description,
            audience=audience,
            kind=kind,
            minutes=minutes,
            code=code,
            allowed_block_types=allowed_block_types,
            intake=intake,
            lesson_format="blocks",
        )
        db.commit()
        db.refresh(goal)
        return CourseBody(course_out(db, goal))
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
