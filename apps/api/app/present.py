from __future__ import annotations

from app.engine.defaults import age_band_for
from app.models import effective_child_profile
from app.schemas import StudentOut


def student_out(student) -> StudentOut:
    cp = effective_child_profile(student)
    return StudentOut(
        id=student.id,
        slug=student.slug,
        display_name=student.display_name,
        age=student.age,
        age_band=age_band_for(student.age),
        reading_level=student.reading_level or cp["reading_level"],
        modality=student.modality or cp["explanation_style"],
        interests=[str(item) for item in (student.interests or [])],
        grade_band=cp["grade_band"],
        response_length=cp["response_length"],
        expression_style=cp["expression_style"],
        explanation_style=cp["explanation_style"],
        challenge_appetite=cp["challenge_appetite"],
        communication_tone=cp["communication_tone"],
        learning_support=cp["learning_support"],
        speech_mode=cp["speech_mode"],
        interest_tags=list(cp["interest_tags"]),
        tutor_model=cp["tutor_model"],
        child_profile=cp,
        tutor_persona=student.tutor_persona or "",
        tutor_lexicon=student.tutor_lexicon or "",
        tutor_metaphors=student.tutor_metaphors or "",
        tutor_sidekick=student.tutor_sidekick or "",
        tutor_socratic_strictness=student.tutor_socratic_strictness or "balanced",
        tutor_struggle_window=student.tutor_struggle_window or "minimum",
        tutor_anti_spoiler=bool(student.tutor_anti_spoiler),
        tutor_pacing=student.tutor_pacing or "short-turns-one-question",
        preferred_tutor_profile_id=getattr(student, "preferred_tutor_profile_id", None),
        is_test=bool(getattr(student, "is_test", False)),
    )
