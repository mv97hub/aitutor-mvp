"""Cost and speed of AI Test Children runs, goals lessons beside block lessons."""

from __future__ import annotations

import uuid
from statistics import median

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.harness_checks import _LEAK
from app.item_spec import finish_depth_of, key_item_text, tutor_spec
from app.models import HarnessChat, HarnessRun, HarnessTurn, KcSession


def _median(values: list[float]) -> float | None:
    clean = [float(value) for value in values if value is not None]
    if not clean:
        return None
    return float(median(clean))


def _mean(values: list[float]) -> float | None:
    clean = [float(value) for value in values if value is not None]
    if not clean:
        return None
    return sum(clean) / len(clean)


def _usd(value: object) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def lesson_shape(spec: object) -> dict:
    """The current goals lesson: outcomes, key items, and Basic / Deeper / Expert."""
    stored = tutor_spec(spec)
    outcomes = []
    for item in stored.get("outcomes") or []:
        if not isinstance(item, dict):
            continue
        outcomes.append({
            "id": str(item.get("id") or ""),
            "text": str(item.get("text") or ""),
            "basic": str(item.get("basic") or ""),
            "deeper": str(item.get("deeper") or ""),
            "expert": str(item.get("expert") or ""),
        })
    key_items = []
    for item in stored.get("key_items") or []:
        if isinstance(item, dict):
            key_items.append({
                "text": key_item_text(item),
                "basic": str(item.get("basic") or ""),
                "deeper": str(item.get("deeper") or ""),
                "expert": str(item.get("expert") or ""),
            })
        else:
            text = key_item_text(item)
            if text:
                key_items.append({"text": text, "basic": "", "deeper": "", "expert": ""})
    return {
        "finish_depth": finish_depth_of(stored),
        "outcomes": outcomes,
        "key_items": key_items,
    }


def _chat_metrics(db: Session, chat: HarnessChat) -> dict:
    turns = list(db.scalars(select(HarnessTurn).where(HarnessTurn.chat_id == chat.id).order_by(HarnessTurn.seq)))
    elapsed = [int(turn.elapsed_ms or 0) for turn in turns if int(turn.elapsed_ms or 0) > 0]
    session = db.get(KcSession, chat.session_id) if chat.session_id else None
    state = session.item_state if session is not None and isinstance(session.item_state, dict) else {}
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    core = [row for row in goals.values() if isinstance(row, dict) and str(row.get("priority") or "core") == "core"]
    shown = [row for row in core if str(row.get("status") or "") == "shown"]
    signals = state.get("signals") if isinstance(state.get("signals"), dict) else {}
    claims_made = int(state.get("claims_made") or 0)
    claims_rejected = int(state.get("claims_rejected") or 0)
    leaks = 0
    for turn in turns:
        after = turn.session_after if isinstance(turn.session_after, dict) else {}
        reply = str(after.get("tutor_reply") or "")
        if reply and _LEAK.search(reply):
            leaks += 1
    settings = chat.settings_copy if isinstance(chat.settings_copy, dict) else {}
    spec = settings.get("learning_spec") if isinstance(settings.get("learning_spec"), dict) else {}
    if not spec and state.get("spec"):
        spec = state.get("spec")
    return {
        "chat_id": str(chat.id),
        "ended_how": chat.ended_how or "",
        "finished": chat.ended_how == "completed" or (session is not None and session.status == "completed"),
        "turns": int(chat.turn_count or len(turns)),
        "cost_usd": _usd(chat.cost_usd),
        "median_turn_ms": _median(elapsed),
        "mean_turn_ms": _mean(elapsed),
        "lesson_format": str(settings.get("lesson_format") or ("items" if session and session.recipe == "item_walk" else "blocks")),
        "lesson_shape": lesson_shape(spec) if spec else None,
        "core_total": len(core),
        "core_shown_independently": len(shown),
        "lenient_suspect": int(state.get("lenient_suspect") or 0),
        "claims_made": claims_made,
        "claims_rejected": claims_rejected,
        "disputes": int(state.get("disputes") or 0),
        "voided_checks": int(state.get("voided_checks") or 0),
        "questions_asked": int(signals.get("questions_asked") or 0),
        "own_words_turns": int(signals.get("own_words_turns") or 0),
        "stalled": chat.ended_how in {"stuck", "turn_limit"},
        "leaks": leaks,
        "checks": [
            {
                "id": check_id,
                "question": str(check.get("question") or ""),
                "options": list(check.get("options") or []),
                "key_index": check.get("key_index"),
                "why": str(check.get("why") or ""),
            }
            for check_id, check in (state.get("checks") or {}).items()
            if isinstance(check, dict)
        ] if isinstance(state.get("checks"), dict) else [],
    }


def summarize_run(db: Session, run_id: uuid.UUID) -> dict:
    run = db.get(HarnessRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="That run was not found.")
    chats = list(db.scalars(select(HarnessChat).where(HarnessChat.run_id == run.id).order_by(HarnessChat.created_at)))
    rows = [_chat_metrics(db, chat) for chat in chats]
    finished = [row for row in rows if row["finished"]]
    costs = [row["cost_usd"] for row in rows if row["cost_usd"] is not None]
    speeds = [row["median_turn_ms"] for row in rows if row["median_turn_ms"] is not None]
    core_total = sum(row["core_total"] for row in rows)
    independent = sum(row["core_shown_independently"] for row in rows)
    claims_made = sum(row["claims_made"] for row in rows)
    claims_rejected = sum(row["claims_rejected"] for row in rows)
    own_words = sum(row["own_words_turns"] for row in rows)
    formats = {row["lesson_format"] for row in rows}
    shapes = [row["lesson_shape"] for row in rows if row["lesson_shape"]]
    return {
        "run_id": str(run.id),
        "status": run.status,
        "lesson_format": next(iter(formats)) if len(formats) == 1 else "mixed",
        "chats": len(rows),
        "lessons_finished": len(finished),
        "turns_to_finish": _median([row["turns"] for row in finished]),
        "cost_per_lesson_usd": _mean([row["cost_usd"] for row in finished if row["cost_usd"] is not None])
        if finished else _mean(costs),
        "median_turn_ms": _median(speeds),
        "mean_turn_ms": _mean(speeds),
        "share_shown_independently": (independent / core_total) if core_total else None,
        "lenient_suspect": sum(row["lenient_suspect"] for row in rows),
        "lenient_suspect_rate": (
            sum(row["lenient_suspect"] for row in rows) / own_words if own_words else None
        ),
        "claims_rejected_rate": (claims_rejected / claims_made) if claims_made else None,
        "disputes": sum(row["disputes"] for row in rows),
        "voided_checks": sum(row["voided_checks"] for row in rows),
        "questions_asked": sum(row["questions_asked"] for row in rows),
        "stalled_share": (sum(1 for row in rows if row["stalled"]) / len(rows)) if rows else None,
        "leaks": sum(row["leaks"] for row in rows),
        "lesson_shape": shapes[0] if shapes else None,
        "stored_checks": sum(len(row["checks"]) for row in rows),
        "chat_rows": rows,
    }


def compare_runs(db: Session, goals_run_id: uuid.UUID, block_run_id: uuid.UUID) -> dict:
    goals = summarize_run(db, goals_run_id)
    blocks = summarize_run(db, block_run_id)
    goals_cost = goals.get("cost_per_lesson_usd")
    block_cost = blocks.get("cost_per_lesson_usd")
    goals_speed = goals.get("median_turn_ms")
    block_speed = blocks.get("median_turn_ms")
    return {
        "goals": goals,
        "blocks": blocks,
        "cost_ratio": (goals_cost / block_cost) if goals_cost and block_cost else None,
        "speed_delta_ms": (goals_speed - block_speed) if goals_speed is not None and block_speed is not None else None,
        "note": (
            "Cost is tutor plus child spend stored on each chat. Speed is the median tutor-call "
            "duration recorded on harness turns. A goals lesson uses the current shape: component "
            "outcomes, key items, and Basic, Deeper, and Expert finish depth."
        ),
    }
