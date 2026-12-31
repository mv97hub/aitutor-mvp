"""One owned goals-tutor turn: score the reply, then write the prompt and token logs."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.harness import refresh_harness_session_cost
from app.kc import append_kc_model_prompt, apply_decision, commit_speech_opening, record_speech
from app.models import KcMessage, KcSession
from app.token_usage import record_token_usage


def _message_id(value: object) -> uuid.UUID | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return uuid.UUID(text)
    except ValueError:
        return None


def latest_assistant_id(session_payload: dict) -> uuid.UUID | None:
    messages = session_payload.get("messages") if isinstance(session_payload.get("messages"), list) else []
    for message in reversed(messages):
        if isinstance(message, dict) and message.get("role") == "assistant" and message.get("id"):
            return _message_id(message.get("id"))
    return None


def write_turn_logs(db: Session, session: KcSession, body: dict, *, kind: str, session_payload: dict) -> None:
    """Store the prompt and token counts for this turn. A missing log does not undo the score."""
    system_prompt = str(body.get("system_prompt") or "").strip()
    model = str(body.get("model") or "").strip()
    messages = body.get("log_messages")
    if messages is None:
        messages = body.get("messages")
    if not isinstance(messages, list):
        messages = []
    message_id = _message_id(body.get("message_id")) or latest_assistant_id(session_payload)
    if message_id is not None:
        linked = db.get(KcMessage, message_id)
        if linked is None or linked.session_id != session.id:
            message_id = latest_assistant_id(session_payload)
    try:
        if system_prompt:
            append_kc_model_prompt(
                db,
                session,
                system_prompt,
                messages,
                model,
                message_id,
                list(body.get("rubric_met") or []),
                body.get("misconception"),
                body.get("log_decision") if isinstance(body.get("log_decision"), dict) else body.get("item_decision"),
            )
        if kind in {"speak", "answer"} and (
            body.get("input_tokens") is not None
            or body.get("output_tokens") is not None
            or body.get("cached_tokens") is not None
            or model
        ):
            record_token_usage(
                db,
                session,
                kind=kind,
                model=model,
                input_tokens=body.get("input_tokens") or 0,
                output_tokens=body.get("output_tokens") or 0,
                cached_tokens=body.get("cached_tokens") or 0,
                message_id=message_id,
            )
            if kind == "answer":
                refresh_harness_session_cost(db, session.id)
    except Exception:
        # The reply and score are already stored. A later retry replays that receipt.
        return


def complete_answer_turn(db: Session, session: KcSession, body: dict) -> dict:
    """Score the tutor object and write this turn's logs in the same request."""
    result = apply_decision(db, session, body)
    if not result.get("replayed"):
        write_turn_logs(db, session, body, kind="answer", session_payload=result)
    return result


def complete_opening_turn(db: Session, session: KcSession, body: dict) -> dict:
    """Store the opening reply and write this turn's logs in the same request."""
    if body.get("turn_id"):
        result = commit_speech_opening(
            db,
            session,
            turn_id=str(body.get("turn_id") or ""),
            content=str(body.get("content") or body.get("reply") or ""),
            generated_mcq=body.get("generated_mcq"),
            safety_flag=str(body.get("safety_flag") or "none"),
            item_decision=body.get("item_decision") if isinstance(body.get("item_decision"), dict) else None,
        )
    else:
        result = record_speech(
            db,
            session,
            str(body.get("content") or body.get("reply") or ""),
            body.get("generated_mcq"),
            str(body.get("safety_flag") or "none"),
            body.get("item_decision") if isinstance(body.get("item_decision"), dict) else None,
        )
    if not result.get("replayed"):
        write_turn_logs(db, session, body, kind="speak", session_payload=result)
    return result
