from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.engine.defaults import profile_for_age
from app.flow import apply_student_profile, unique_student_slug
from app.models import (
    KcSession,
    Student,
    effective_child_profile,
    grade_band_for_age,
    normalize_child_profile,
)
from app.present import student_out
from app.schemas import (
    ProfileDefaults,
    StudentCreate,
    StudentOut,
    StudentPatch,
    StudentTutorProfileIn,
)
from app.tutor_profile import ensure_default_profile, get_profile_by_id_or_slug

router = APIRouter()

ROSTER = ["iron-man", "storm", "spider-man", "wolverine"]


def _provided(body) -> set[str]:
    return set(body.model_fields_set)


def _clean_list(values: list[str] | str | None) -> list[str]:
    if not values:
        return []
    if isinstance(values, str):
        return [item.strip() for item in values.split(",") if item and item.strip()]
    return [item.strip() for item in values if item and item.strip()]


def _apply_child_profile_updates(student: Student, body, provided: set[str], *, age_changed: bool = False) -> None:
    current = effective_child_profile(student)
    raw = dict(current)
    if "child_profile" in provided and isinstance(body.child_profile, dict):
        raw.update(body.child_profile)
    for key in (
        "grade_band",
        "reading_level",
        "response_length",
        "expression_style",
        "explanation_style",
        "challenge_appetite",
        "communication_tone",
        "learning_support",
        "speech_mode",
        "interest_tags",
        "tutor_model",
    ):
        if key in provided and getattr(body, key) is not None:
            raw[key] = getattr(body, key)
    if "modality" in provided and body.modality is not None and "explanation_style" not in provided:
        raw["explanation_style"] = body.modality.strip()
    if "interests" in provided and body.interests is not None:
        if isinstance(body.interests, str):
            raw["interests"] = body.interests.strip()[:120]
        elif isinstance(body.interests, list):
            raw["interests"] = ", ".join(_clean_list(body.interests))[:120]
    if age_changed and "grade_band" not in provided and not (
        "child_profile" in provided and isinstance(body.child_profile, dict) and "grade_band" in body.child_profile
    ):
        raw["grade_band"] = grade_band_for_age(student.age)
    student.child_profile = normalize_child_profile(
        raw,
        age=student.age,
        reading_level=student.reading_level,
        modality=student.modality,
        interests=student.interests,
    )
    if "explanation_style" in provided and body.explanation_style and "modality" not in provided:
        student.modality = student.child_profile["explanation_style"]
    if "reading_level" not in provided and "child_profile" in provided and isinstance(body.child_profile, dict) and body.child_profile.get("reading_level"):
        student.reading_level = str(body.child_profile["reading_level"]).strip()
    if "interests" not in provided and "child_profile" in provided and isinstance(body.child_profile, dict) and "interests" in body.child_profile:
        student.interests = _clean_list(str(body.child_profile.get("interests") or ""))


@router.get("/profile-defaults", response_model=ProfileDefaults)
def profile_defaults(age: int) -> ProfileDefaults:
    if age < 4 or age > 120:
        raise HTTPException(status_code=422, detail="Age must be from 4 to 120")
    profile = profile_for_age(age)
    return ProfileDefaults(
        age_band=profile.age_band,
        reading_level=profile.reading_level,
        modality=profile.modality,
        interests=[],
        tutor_persona=profile.persona,
        tutor_lexicon=profile.lexicon,
        tutor_metaphors=profile.metaphors,
        tutor_sidekick=profile.sidekick,
        tutor_socratic_strictness=profile.socratic_strictness,
        tutor_struggle_window=profile.struggle_window,
        tutor_anti_spoiler=profile.anti_spoiler,
        tutor_pacing=profile.pacing,
    )


@router.get("/students", response_model=list[StudentOut])
def list_students(include_test: bool = False, db: Session = Depends(get_db)) -> list[StudentOut]:
    stmt = select(Student)
    if not include_test:
        stmt = stmt.where(Student.is_test.is_(False))
    students = list(db.scalars(stmt).all())
    students.sort(
        key=lambda student: (
            ROSTER.index(student.slug) if student.slug in ROSTER else len(ROSTER),
            student.display_name.lower(),
        )
    )
    return [student_out(student) for student in students]


@router.post("/students", response_model=StudentOut)
def create_student(body: StudentCreate, db: Session = Depends(get_db)) -> StudentOut:
    name = body.display_name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Name is required")
    student = Student(slug=unique_student_slug(db, name), display_name=name, age=body.age)
    provided = _provided(body)
    if "reading_level" in provided and body.reading_level is not None:
        student.reading_level = body.reading_level.strip()
    if "modality" in provided and body.modality is not None:
        student.modality = body.modality.strip()
    if "interests" in provided:
        student.interests = _clean_list(body.interests)
    if "tutor_persona" in provided and body.tutor_persona is not None:
        student.tutor_persona = body.tutor_persona.strip()
    if "tutor_lexicon" in provided and body.tutor_lexicon is not None:
        student.tutor_lexicon = body.tutor_lexicon.strip()
    if "tutor_metaphors" in provided and body.tutor_metaphors is not None:
        student.tutor_metaphors = body.tutor_metaphors.strip()
    if "tutor_sidekick" in provided and body.tutor_sidekick is not None:
        student.tutor_sidekick = body.tutor_sidekick.strip()
    if "tutor_socratic_strictness" in provided and body.tutor_socratic_strictness is not None:
        student.tutor_socratic_strictness = body.tutor_socratic_strictness.strip()
    if "tutor_struggle_window" in provided and body.tutor_struggle_window is not None:
        student.tutor_struggle_window = body.tutor_struggle_window.strip()
    if "tutor_anti_spoiler" in provided and body.tutor_anti_spoiler is not None:
        student.tutor_anti_spoiler = body.tutor_anti_spoiler
    if "tutor_pacing" in provided and body.tutor_pacing is not None:
        student.tutor_pacing = body.tutor_pacing.strip()
    apply_student_profile(student, provided=provided)
    _apply_child_profile_updates(student, body, provided, age_changed=True)
    db.add(student)
    db.flush()
    return student_out(student)


@router.patch("/students/{student_id}", response_model=StudentOut)
def patch_student(student_id: UUID, body: StudentPatch, db: Session = Depends(get_db)) -> StudentOut:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")
    provided = _provided(body)
    age_changed = False
    if "age" in provided and body.age is not None:
        age_changed = student.age != body.age
        student.age = body.age
    if "reading_level" in provided and body.reading_level is not None:
        student.reading_level = body.reading_level.strip()
    if "modality" in provided and body.modality is not None:
        student.modality = body.modality.strip()
    if "interests" in provided:
        student.interests = _clean_list(body.interests)
    if "tutor_persona" in provided and body.tutor_persona is not None:
        student.tutor_persona = body.tutor_persona.strip()
    if "tutor_lexicon" in provided and body.tutor_lexicon is not None:
        student.tutor_lexicon = body.tutor_lexicon.strip()
    if "tutor_metaphors" in provided and body.tutor_metaphors is not None:
        student.tutor_metaphors = body.tutor_metaphors.strip()
    if "tutor_sidekick" in provided and body.tutor_sidekick is not None:
        student.tutor_sidekick = body.tutor_sidekick.strip()
    if "tutor_socratic_strictness" in provided and body.tutor_socratic_strictness is not None:
        student.tutor_socratic_strictness = body.tutor_socratic_strictness.strip()
    if "tutor_struggle_window" in provided and body.tutor_struggle_window is not None:
        student.tutor_struggle_window = body.tutor_struggle_window.strip()
    if "tutor_anti_spoiler" in provided and body.tutor_anti_spoiler is not None:
        student.tutor_anti_spoiler = body.tutor_anti_spoiler
    if "tutor_pacing" in provided and body.tutor_pacing is not None:
        student.tutor_pacing = body.tutor_pacing.strip()
    if "preferred_tutor_profile_id" in provided:
        _assign_student_tutor_profile(db, student, body.preferred_tutor_profile_id)
    _apply_child_profile_updates(student, body, provided, age_changed=age_changed)
    db.flush()
    return student_out(student)


def _assign_student_tutor_profile(
    db: Session,
    student: Student,
    raw_profile_id: str | int | None,
) -> None:
    ensure_default_profile(db)
    resolved_id: str | None = None
    if raw_profile_id is not None and str(raw_profile_id).strip():
        target = get_profile_by_id_or_slug(db, raw_profile_id)
        if target is None:
            raise HTTPException(status_code=404, detail="Tutor profile not found")
        resolved_id = target.id
    student.preferred_tutor_profile_id = resolved_id
    open_sessions = list(
        db.scalars(
            select(KcSession).where(
                KcSession.student_id == student.id,
                KcSession.status == "in_progress",
            )
        )
    )
    for sess in open_sessions:
        sess.tutor_profile_id = resolved_id


@router.put("/students/{student_id}/tutor-profile", response_model=StudentOut)
def put_student_tutor_profile(
    student_id: UUID,
    body: StudentTutorProfileIn,
    db: Session = Depends(get_db),
) -> StudentOut:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found")
    _assign_student_tutor_profile(db, student, body.tutor_profile_id)
    db.flush()
    return student_out(student)
