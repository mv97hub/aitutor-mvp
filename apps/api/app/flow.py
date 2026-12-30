from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine.defaults import profile_for_age
from app.models import Student


def now() -> datetime:
    return datetime.now(timezone.utc)


def _unique_slug(taken, title: str, fallback: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48] or fallback
    slug = base
    suffix = 2
    while taken(slug):
        slug = f"{base[:40]}-{suffix}"
        suffix += 1
    return slug


def unique_student_slug(db: Session, name: str) -> str:
    return _unique_slug(
        lambda slug: db.scalar(select(Student.id).where(Student.slug == slug)) is not None,
        name,
        "learner",
    )


def apply_student_profile(student: Student, *, provided: set[str]) -> None:
    """Fill any layer field the request left out from the age-band defaults."""
    profile = profile_for_age(student.age)
    if "reading_level" not in provided:
        student.reading_level = profile.reading_level
    if "modality" not in provided:
        student.modality = profile.modality
    if "interests" not in provided:
        student.interests = []
    if "tutor_persona" not in provided:
        student.tutor_persona = profile.persona
    if "tutor_lexicon" not in provided:
        student.tutor_lexicon = profile.vocabulary_register
    if "tutor_metaphors" not in provided:
        student.tutor_metaphors = profile.metaphors
    if "tutor_sidekick" not in provided:
        student.tutor_sidekick = profile.sidekick
    if "tutor_socratic_strictness" not in provided:
        student.tutor_socratic_strictness = profile.socratic_strictness
    if "tutor_struggle_window" not in provided:
        student.tutor_struggle_window = profile.struggle_window
    if "tutor_anti_spoiler" not in provided:
        student.tutor_anti_spoiler = profile.anti_spoiler
    if "tutor_pacing" not in provided:
        student.tutor_pacing = profile.pacing
