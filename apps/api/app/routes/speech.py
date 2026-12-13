"""Two-way Qwen Audio 3.1 speech context, Tier-2 static TTS cache, and speech token usage routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    KcGoal,
    KcNode,
    KcSession,
    LearnerCourseState,
    Student,
    TutorProfile,
)
from app.speech_policy import (
    CACHE_KEY_RE,
    MAX_TTS_CACHE_BYTES,
    VALID_SURFACES,
    build_spoiler_safe_context_hint,
    get_tts_cache_entry,
    put_tts_cache_entry,
    resolve_speech_policy,
)
from app.token_usage import record_speech_usage, usage_out

router = APIRouter(prefix="/kc/speech", tags=["speech"])


class SpeechUsageIn(BaseModel):
    student_id: UUID
    kind: str = Field(..., pattern="^(tts|asr)$")
    model: str = Field(default="", max_length=120)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cached_tokens: int = Field(default=0, ge=0)
    session_id: UUID | None = None
    course_id: UUID | None = None


def _tutor_persona_for(
    db: Session,
    *,
    session: KcSession | None,
    course_id: UUID | None,
    student: Student,
) -> str | None:
    profile: TutorProfile | None = None
    if session is not None and session.tutor_profile_id:
        profile = db.get(TutorProfile, session.tutor_profile_id)
    if profile is None and course_id is not None:
        cstate = db.scalar(
            select(LearnerCourseState).where(
                LearnerCourseState.student_id == student.id,
                LearnerCourseState.goal_id == course_id,
            )
        )
        if cstate is not None and getattr(cstate, "tutor_profile_id", None):
            profile = db.get(TutorProfile, cstate.tutor_profile_id)
    if profile is None:
        profile = db.scalar(select(TutorProfile).where(TutorProfile.is_default.is_(True)))
    if profile is not None:
        persona = str(getattr(profile, "persona", "") or "").strip()
        if persona:
            return persona
    return (student.tutor_persona or "").strip() or None


@router.get("/context")
def speech_context(
    student_id: UUID = Query(...),
    surface: str = Query(default="lesson"),
    course_id: UUID | None = Query(default=None),
    session_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    surf = (surface or "lesson").strip().lower()
    if surf not in VALID_SURFACES:
        raise HTTPException(status_code=422, detail=f"surface must be one of {', '.join(VALID_SURFACES)}.")

    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="That child was not found.")

    session: KcSession | None = None
    if session_id is not None:
        cand = db.get(KcSession, session_id)
        if cand is not None and cand.student_id == student.id:
            session = cand

    resolved_course_id = course_id or (session.goal_id if session is not None else None)
    course_state: LearnerCourseState | None = None
    goal: KcGoal | None = None
    if resolved_course_id is not None:
        goal = db.get(KcGoal, resolved_course_id)
        course_state = db.scalar(
            select(LearnerCourseState).where(
                LearnerCourseState.student_id == student.id,
                LearnerCourseState.goal_id == resolved_course_id,
            )
        )

    persona = _tutor_persona_for(db, session=session, course_id=resolved_course_id, student=student)
    policy = resolve_speech_policy(student, course_state=course_state, tutor_persona=persona)

    active_block: dict | None = None
    node_title = ""
    block_state: dict | None = None
    if surf == "lesson" and session is not None:
        node = db.get(KcNode, session.kc_id)
        if node is not None:
            node_title = node.title or ""
            blocks = node.blocks if isinstance(node.blocks, list) else []
            if session.active_block_id:
                for cand in blocks:
                    if isinstance(cand, dict) and str(cand.get("id") or "") == session.active_block_id:
                        active_block = cand
                        break
            if active_block is None:
                idx = int(session.step or 0)
                if 0 <= idx < len(blocks) and isinstance(blocks[idx], dict):
                    active_block = blocks[idx]
        block_state = session.active_block_state if isinstance(session.active_block_state, dict) else {}

    context_hint = build_spoiler_safe_context_hint(
        surface=surf,
        goal_title=goal.title if goal is not None else "",
        active_block=active_block,
        substep=str((block_state or {}).get("substep") or ""),
        node_title=node_title,
        block_state=block_state,
    )

    return {
        **policy,
        "surface": surf,
        "context_hint": context_hint,
    }


@router.get("/tts-cache/{cache_key}")
def fetch_tts_cache(cache_key: str, db: Session = Depends(get_db)) -> Response:
    if not CACHE_KEY_RE.fullmatch(cache_key or ""):
        raise HTTPException(status_code=422, detail="cache_key must be a 64-char hex SHA-256.")
    row = get_tts_cache_entry(db, cache_key)
    if row is None:
        raise HTTPException(status_code=404, detail="TTS cache miss.")
    db.commit()
    return Response(
        content=row.audio_bytes,
        media_type=row.mime_type or "audio/mpeg",
        headers={
            "X-TTS-Cache": "HIT",
            "X-TTS-Model": row.model,
            "Cache-Control": "public, max-age=86400",
        },
    )


@router.put("/tts-cache/{cache_key}")
async def store_tts_cache(
    cache_key: str,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    if not CACHE_KEY_RE.fullmatch(cache_key or ""):
        raise HTTPException(status_code=422, detail="cache_key must be a 64-char hex SHA-256.")
    body = await request.body()
    if len(body) == 0:
        raise HTTPException(status_code=422, detail="TTS audio body cannot be empty.")
    if len(body) > MAX_TTS_CACHE_BYTES:
        raise HTTPException(status_code=413, detail="TTS audio clip exceeds 512 KB cache limit.")

    model = (request.headers.get("x-tts-model") or "qwen/qwen-audio-3.1-tts-next").strip()
    preset = (request.headers.get("x-tts-preset") or "warm_coach").strip()
    speed = (request.headers.get("x-tts-speed") or "1.00").strip()
    mime_type = (request.headers.get("content-type") or "audio/mpeg").split(";")[0].strip()

    row = put_tts_cache_entry(
        db,
        cache_key=cache_key,
        model=model,
        voice_preset=preset,
        speed=speed,
        mime_type=mime_type or "audio/mpeg",
        audio_bytes=body,
    )
    db.commit()
    return {"stored": True, "cache_key": row.cache_key, "byte_length": row.byte_length}


@router.post("/usage")
def log_speech_usage(body: SpeechUsageIn, db: Session = Depends(get_db)) -> dict:
    row = record_speech_usage(
        db,
        student_id=body.student_id,
        kind=body.kind,
        model=body.model,
        input_tokens=body.input_tokens,
        output_tokens=body.output_tokens,
        cached_tokens=body.cached_tokens,
        session_id=body.session_id,
        course_id=body.course_id,
    )
    db.commit()
    return usage_out(row)
