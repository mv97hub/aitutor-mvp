"""Graph-2 API endpoints: shared eight-spoke radar and post-close batch judge handshakes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.graph2 import (
    apply_judge_results,
    build_radar_payload,
    mark_judge_failed,
    prepare_judge_request,
)
from app.models import KcSession, Student

router = APIRouter()


class JudgeGradeIn(BaseModel):
    skill: str
    grade: int = Field(ge=0, le=3)
    quote: str = ""
    rationale: str = ""


class JudgeResultIn(BaseModel):
    grades: list[JudgeGradeIn] = Field(default_factory=list)
    multi_perspective_synthesis: bool = False


def _student_or_404(db: Session, student_id: uuid.UUID) -> Student:
    row = db.get(Student, student_id)
    if row is None:
        raise HTTPException(status_code=404, detail="That student was not found.")
    return row


def _session_or_404(db: Session, session_id: uuid.UUID) -> KcSession:
    row = db.get(KcSession, session_id)
    if row is None:
        raise HTTPException(status_code=404, detail="That session is not open.")
    return row


@router.get("/kc/students/{student_id}/radar")
def get_student_radar(student_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    """Shared eight-spoke radar payload for child Detailed Progress."""
    student = _student_or_404(db, student_id)
    return build_radar_payload(db, student.id)


@router.post("/kc/tutor/sessions/{session_id}/graph2/judge-prompt")
def post_graph2_judge_prompt(session_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    """Build the single post-close 0-3 batch judge prompt + strict JSON schema."""
    session = _session_or_404(db, session_id)
    if session.recipe == "item_walk":
        from app.graph2.items_adapter import adapt_goals_session, judge_spec
        from app.graph2.judge import build_judge_bundle
        from app.graph2.signals import analyze_component_close
        from app.graph2.state import is_harness_student_or_session
        from app.models import KcEvidence, KcMessage, KcNode, Student

        student = db.get(Student, session.student_id)
        if student is None or is_harness_student_or_session(db, student=student, session=session):
            return {"skipped": True, "reason": "harness_or_missing"}
        if session.status != "completed":
            return {"skipped": True, "reason": "session_not_completed"}
        if session.graph2_judge_status == "completed":
            return {"skipped": True, "reason": "already_completed"}
        node = db.get(KcNode, session.kc_id)
        if node is None:
            return {"skipped": True, "reason": "missing_component"}
        evidence = [
            {
                "item_id": row.item_id,
                "kind": row.kind,
                "status": row.status,
                "with_help": row.with_help,
                "quote": row.quote,
                "message_seq": row.message_seq,
            }
            for row in db.scalars(select(KcEvidence).where(KcEvidence.session_id == session.id))
        ]
        messages = [
            {"role": message.role, "content": message.content, "seq": message.seq, "step": message.step}
            for message in db.scalars(select(KcMessage).where(KcMessage.session_id == session.id).order_by(KcMessage.seq))
        ]
        adapted = adapt_goals_session(evidence=evidence, messages=messages)
        analysis = analyze_component_close(
            mastery_spec=judge_spec(node),
            blocks=adapted["blocks"],
            block_results=adapted["block_results"],
            messages=adapted["messages"],
            component_verdict=str(session.verdict or ""),
        )
        if not analysis.eligible_skills:
            session.graph2_judge_status = "skipped"
            db.flush()
            return {"skipped": True, "reason": "no_eligible_skills"}
        bundle = build_judge_bundle(component_title=node.title, eligible_skills=analysis.eligible_skills)
        return {"skipped": False, "session_id": str(session.id), **bundle}
    return prepare_judge_request(db, session)


@router.post("/kc/tutor/sessions/{session_id}/graph2/judge-result")
def post_graph2_judge_result(
    session_id: uuid.UUID,
    body: JudgeResultIn,
    db: Session = Depends(get_db),
) -> dict:
    """Validate and apply post-close batch judge grades (idempotent per session+skill)."""
    session = _session_or_404(db, session_id)
    try:
        return apply_judge_results(db, session, body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/kc/tutor/sessions/{session_id}/graph2/judge-failed")
def post_graph2_judge_failed(session_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    """Record a batch judge failure while preserving sync biomarkers, end card, and prior note."""
    return mark_judge_failed(db, _session_or_404(db, session_id))
