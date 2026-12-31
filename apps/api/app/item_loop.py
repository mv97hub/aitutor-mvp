"""Turn loop for a learning-goals lesson."""

from __future__ import annotations

import random
import re
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.ai_safety import AiSafetyError, normalize_safety_flag, read_ai_safety, record_safety_event
from app.item_prompt import build_tutor_prompt, pathway_summary
from app.lesson_diagram import kept_lesson_diagram, stored_lesson_diagram
from app.item_cues import (
    check_could_not_open_line,
    deeper_ask_line,
    is_bare_yes,
    is_start_over,
    is_stuck_nudge,
    last_tutor_question,
    missing_piece_line,
    own_words_needed_line,
    shorter_question,
    stuck_nudge_reply,
    tutor_asked_question,
    unmet_finish_goal,
)
from app.item_score import apply_claims, check_shown_depth, is_new_case, mark_check, recompute, set_latch, verdict, void_check
from app.item_spec import (
    BUILT_STEERING_MODES,
    depth_label,
    depth_rank,
    depth_subtitle,
    depth_word,
    done_rule_of,
    finish_depth_of,
    key_item_text,
    spec_problems,
    store_spec,
    tutor_spec,
)
from app.models import KcEvidence, KcGoal, KcMessage, KcNode, KcSession, Student, effective_child_profile
from app.video_links import stored_video_links

_SPACE = re.compile(r"\s+")
_REACH_LEVEL = re.compile(r"\bhelp me reach (basic|deeper|expert)\b", re.I)
_CHECK_LEVEL = re.compile(r"\b(?:test me|quiz me|give me|try)\b.*\b(basic|deeper|expert)\b", re.I)
_NATURAL_BASIC = re.compile(r"\b(?:walk me through the )?big picture\b", re.I)
_NATURAL_DEEPER = re.compile(r"\b(?:why and how to use|help me understand why)\b", re.I)
_NATURAL_EXPERT = re.compile(r"\b(?:limits and edge cases|challenge me on limits)\b", re.I)


def _requested_depth_from_text(answer: str) -> str:
    text = str(answer or "")
    match = _REACH_LEVEL.search(text)
    if match:
        return depth_word(match.group(1))
    check_match = _CHECK_LEVEL.search(text)
    if check_match:
        return depth_word(check_match.group(1))
    if _NATURAL_EXPERT.search(text):
        return "expert"
    if _NATURAL_DEEPER.search(text):
        return "deeper"
    if _NATURAL_BASIC.search(text):
        return "basic"
    return ""
_INTENTS = {
    "check",
    "example",
    "deeper",
    "again",
    "wonder",
    "continue",
    "stuck",
    "dispute",
    "retry",
    "explain",
    "save_wonder",
    "explore_wonder",
    "move_on",
    "show",
}
_BUTTON_INTENTS = {"check", "example", "deeper", "again", "wonder", "continue"}
_NAMED_BUTTON_INTENTS = {"check", "deeper", "again"}
_MAX_BUTTONS = 4
_QUIZ_COUNT = re.compile(r"\b([135])\s+questions?\b", re.I)


def _norm(text: object) -> str:
    return _SPACE.sub(" ", str(text or "")).strip().casefold()


def quiz_request_count(answer: str, intent: str) -> int:
    if intent != "check":
        return 0
    match = _QUIZ_COUNT.search(str(answer or ""))
    if match:
        return int(match.group(1))
    normed = _norm(answer)
    if normed.startswith(("quiz me", "test me", "try a", "try an", "give me a", "give me an")):
        return 1
    return 0


def _contains(haystack: str, needle: str) -> bool:
    text = _norm(needle)
    return len(text) >= 8 and text in _norm(haystack)


def _outcomes(spec: dict) -> list[dict]:
    rows = spec.get("outcomes") if isinstance(spec.get("outcomes"), list) else spec.get("items")
    return [item for item in (rows or []) if isinstance(item, dict)]


def _sentence(item: dict) -> str:
    return str(item.get("text") or item.get("child_text") or "")


def _node_spec(node: KcNode | None) -> dict:
    raw = node.learning_spec if node is not None and isinstance(getattr(node, "learning_spec", None), dict) else {}
    return tutor_spec(raw)


def _frozen_spec(state: dict) -> dict | None:
    frozen = state.get("spec") if isinstance(state, dict) else None
    if isinstance(frozen, dict) and (frozen.get("outcomes") or frozen.get("items") or frozen.get("big_question")):
        return tutor_spec(frozen)
    return None


def session_spec(session: KcSession, node: KcNode | None, *, persist: bool = False, state: dict | None = None) -> dict:
    """The spec this session started with. A later edit of the lesson does not change it."""
    held = state if isinstance(state, dict) else (session.item_state if isinstance(session.item_state, dict) else {})
    frozen = _frozen_spec(held) or _frozen_spec(session.item_state if isinstance(session.item_state, dict) else {})
    if frozen is not None:
        if persist and isinstance(state, dict) and not _frozen_spec(state):
            state["spec"] = store_spec(frozen)
        return frozen
    spec = _node_spec(node)
    if persist and spec:
        stored_spec = store_spec(spec)
        if isinstance(state, dict):
            state["spec"] = stored_spec
        stored = dict(session.item_state or {})
        stored["spec"] = stored_spec
        session.item_state = stored
        flag_modified(session, "item_state")
    return spec


def session_maps(
    session: KcSession,
    goal: KcGoal | None,
    spec: dict,
    *,
    persist: bool = False,
    state: dict | None = None,
) -> list:
    """The maps this session started with. A later course edit does not change them."""
    from app.course_maps import freeze_lesson_maps
    from app.map_crop import freeze_lesson_outlines

    held = state if isinstance(state, dict) else (session.item_state if isinstance(session.item_state, dict) else {})
    frozen = held.get("maps") if isinstance(held.get("maps"), list) else None
    if frozen is None and isinstance(session.item_state, dict) and isinstance(session.item_state.get("maps"), list):
        frozen = session.item_state.get("maps")
    if frozen is not None:
        if persist and isinstance(state, dict) and not isinstance(state.get("maps"), list):
            state["maps"] = list(frozen)
        held_outlines = held.get("map_outlines") if isinstance(held.get("map_outlines"), list) else None
        if held_outlines is None and isinstance(session.item_state, dict) and isinstance(session.item_state.get("map_outlines"), list):
            held_outlines = session.item_state.get("map_outlines")
        if persist and isinstance(state, dict) and held_outlines is not None and not isinstance(state.get("map_outlines"), list):
            state["map_outlines"] = list(held_outlines)
        return list(frozen)
    maps = freeze_lesson_maps(getattr(goal, "maps", None) if goal is not None else [], spec.get("map_ids"))
    outlines = freeze_lesson_outlines(getattr(goal, "map_outlines", None) if goal is not None else [], maps)
    if persist:
        if isinstance(state, dict):
            state["maps"] = maps
            state["map_outlines"] = outlines
        stored = dict(session.item_state or {})
        stored["maps"] = maps
        stored["map_outlines"] = outlines
        session.item_state = stored
        flag_modified(session, "item_state")
    return maps


def session_map_outlines(session: KcSession, state: dict | None = None) -> list:
    """Crop outlines frozen with this session's maps."""
    from app.map_crop import check_course_outlines

    held = state if isinstance(state, dict) else (session.item_state if isinstance(session.item_state, dict) else {})
    raw = held.get("map_outlines") if isinstance(held.get("map_outlines"), list) else None
    if raw is None and isinstance(session.item_state, dict):
        raw = session.item_state.get("map_outlines")
    return check_course_outlines(raw)


def new_item_state(spec: dict, overrides: dict | None = None) -> dict:
    spec = tutor_spec(spec)
    overrides = overrides or {}
    finish = finish_depth_of(spec)
    goals = {}
    for item in _outcomes(spec):
        if not item.get("id"):
            continue
        goal_id = str(item["id"])
        priority = str(overrides.get(goal_id) or item.get("priority") or "core")
        goals[goal_id] = {
            "priority": priority if priority in {"core", "stretch"} else "core",
            "target_level": int(item.get("target_level") or 1),
            "finish_depth": finish,
            "evidence": {"check": "none", "own_words": "none", "new_case": "none"},
            "status": "not_yet",
            "level_shown": 0,
            "depth_shown": 0,
            "depth_help": False,
            "misses": 0,
            "own_words_rejects": 0,
            "help_latch": False,
            "taught": False,
            "tutor_view": 0,
            "child_view": "",
            "dispute_void_used": False,
        }
    state = {
        "version": 1,
        "spec": store_spec(spec),
        "finish_depth": finish,
        "goals": goals,
        "checks": {},
        "open_check_id": None,
        "disputed_check_id": None,
        "buttons": [],
        "dropped_checks": 0,
        "last_dropped_check_reason": "",
        "last_dropped_check_question": "",
        "last_dropped_check_recovered": "",
        "last_move": "",
        "last_item_ids": [],
        "explain_streak": 0,
        "child_turns": 0,
        "wonder_turns_used": 0,
        "ready_to_close": False,
        "notes": [],
        "last_recorded": [],
        "scored_through_seq": 0,
        "signals": {
            "own_words_turns": 0,
            "questions_asked": 0,
            "sure_and_right": 0,
            "hints_used": 0,
            "first_try_checks": 0,
            "checks_answered": 0,
        },
        "skill_tally": {},
        "claims_made": 0,
        "claims_rejected": 0,
        "lenient_suspect": 0,
        "voided_checks": 0,
        "disputes": 0,
        "learner_notes": [],
        "last_intent": "",
    }
    recompute(state)
    return state


def _state(session: KcSession) -> dict:
    state = dict(session.item_state or {})
    if not state.get("goals"):
        return state
    return state


def _save(session: KcSession, state: dict) -> None:
    existing = session.item_state if isinstance(session.item_state, dict) else {}
    if "spec" not in state and isinstance(existing.get("spec"), dict):
        state = dict(state)
        state["spec"] = existing["spec"]
    if "maps" not in state and isinstance(existing.get("maps"), list):
        state = dict(state)
        state["maps"] = list(existing["maps"])
    if "map_outlines" not in state and isinstance(existing.get("map_outlines"), list):
        state = dict(state)
        state["map_outlines"] = list(existing["map_outlines"])
    session.item_state = state
    flag_modified(session, "item_state")


def _messages(db: Session, session: KcSession) -> list[KcMessage]:
    return list(db.scalars(select(KcMessage).where(KcMessage.session_id == session.id).order_by(KcMessage.seq)))


def _message_dicts(messages: list[KcMessage]) -> list[dict]:
    return [{"seq": message.seq, "role": message.role, "content": message.content} for message in messages]


def _message_out(message: KcMessage) -> dict:
    row = {
        "id": str(message.id),
        "role": message.role,
        "content": message.content,
        "seq": message.seq,
        "step": int(message.step or 0),
    }
    diagram = stored_lesson_diagram(getattr(message, "diagram", None))
    if diagram is not None:
        row["diagram"] = diagram
    return row


def open_item_session(
    db: Session,
    student: Student,
    goal: KcGoal,
    node: KcNode,
    *,
    tutor_profile_id: str | int | None,
    fast_open: bool,
) -> KcSession:
    from app.kc import _course_or_404, _ensure_course_run, load_patches, load_targets, resolve_active_profile
    del fast_open
    if not goal.ready:
        raise HTTPException(status_code=422, detail="This course is not ready.")
    spec = node.learning_spec if isinstance(node.learning_spec, dict) else {}
    if spec_problems(spec, goal.outcomes, done_rule_of(goal)):
        raise HTTPException(status_code=422, detail="This lesson has no learning goals yet.")
    mode = str(goal.steering_mode or "")
    if mode not in BUILT_STEERING_MODES:
        raise HTTPException(status_code=422, detail="That steering mode is not built yet.")
    targets = load_targets(db, goal)
    allowed = {item.id for item in targets + load_patches(db, targets)}
    if node.id not in allowed:
        raise HTTPException(status_code=422, detail="That component is not on this course.")
    active_profile = resolve_active_profile(db, student=student, profile_id=tutor_profile_id)
    existing = db.scalar(
        select(KcSession).where(
            KcSession.student_id == student.id,
            KcSession.goal_id == goal.id,
            KcSession.kc_id == node.id,
            KcSession.status == "in_progress",
        )
    )
    from app.item_memory import leave_unfinished_lessons

    leave_unfinished_lessons(db, student, except_session_id=existing.id if existing is not None else None)
    if existing is not None:
        if tutor_profile_id is not None and str(tutor_profile_id).strip():
            existing.tutor_profile_id = active_profile.id
        if str(existing.recipe or "") != "item_walk":
            spec = node.learning_spec if isinstance(node.learning_spec, dict) else {}
            from app.item_memory import priority_overrides

            existing.recipe = "item_walk"
            existing.item_state = new_item_state(spec, priority_overrides(db, student, goal, node))
            existing.steering_mode = mode
            flag_modified(existing, "item_state")
        frozen_spec = session_spec(existing, node, persist=True)
        session_maps(existing, goal, frozen_spec if isinstance(frozen_spec, dict) else {}, persist=True)
        db.flush()
        return existing
    course_run = _ensure_course_run(db, student.id, goal.id)
    from app.item_memory import priority_overrides

    session = KcSession(
        student_id=student.id,
        goal_id=goal.id,
        kc_id=node.id,
        tutor_profile_id=active_profile.id if active_profile is not None else None,
        recipe="item_walk",
        step=0,
        status="in_progress",
        scoring_version=2,
        course_run_id=course_run.id,
        steering_mode=mode,
        item_state=new_item_state(spec, priority_overrides(db, student, goal, node)),
        learner_model=[],
        frozen_tutor_note="",
    )
    db.add(session)
    db.flush()
    session_maps(session, goal, store_spec(spec), persist=True)
    del _course_or_404
    return session


def _evidence_state(kind_state: str) -> str:
    if kind_state == "independent":
        return "done"
    if kind_state == "with_help":
        return "with_help"
    return "open"


def _required_kinds(level: int) -> list[str]:
    if level >= 3:
        return ["new_case"]
    if level == 2:
        return ["check", "own_words"]
    return ["check"]


_THIRD_PERSON_HINT = re.compile(r"^(?:the\s+)?(?:child|learner|student)\s+can\b", re.I)


def _learner_hint(raw: object, fallback: str) -> str:
    text = _SPACE.sub(" ", str(raw or "")).strip()
    if not text:
        return fallback
    return _THIRD_PERSON_HINT.sub("You can", text)


def _depth_hints(item: dict) -> dict[str, str]:
    success = item.get("success") if isinstance(item.get("success"), dict) else {}
    return {
        "basic": _learner_hint(
            item.get("basic") or success.get("line"),
            "Name the main idea and key parts in your own words.",
        ),
        "deeper": _learner_hint(
            item.get("deeper"),
            "Explain why it works and apply it to a new situation.",
        ),
        "expert": _learner_hint(
            item.get("expert"),
            "Spot when the simple rule breaks, catch a common mistake, or teach it clearly.",
        ),
    }


def _reach_prompt(level: str, text: str) -> str:
    cleaned = _SPACE.sub(" ", str(text or "")).strip()
    if level == "basic":
        return f"Walk me through the big picture of {cleaned}"
    if level == "deeper":
        return f"Help me understand why and how to use {cleaned}"
    if level == "expert":
        return f"Challenge me on limits and edge cases for {cleaned}"
    return f"Help me reach {depth_label(level)} on {cleaned}"


def _check_prompt(level: str, text: str) -> str:
    cleaned = _SPACE.sub(" ", str(text or "")).strip()
    article = "an" if level == "expert" else "a"
    return f"Test me with {article} {depth_label(level)} challenge on {cleaned}"


def _active_goal_id(state: dict, spec: dict, goals_out: list[dict], open_check: dict | None) -> str:
    valid_ids = {str(goal.get("id") or "") for goal in goals_out if goal.get("id")}
    if isinstance(open_check, dict):
        for gid in open_check.get("item_ids") or []:
            if str(gid) in valid_ids:
                return str(gid)
    for gid in state.get("last_item_ids") or []:
        if str(gid) in valid_ids:
            return str(gid)
    finish_rank = depth_rank(finish_depth_of(spec))
    for goal in goals_out:
        if goal.get("priority") != "stretch" and depth_rank(goal.get("depth_shown")) < finish_rank:
            return str(goal["id"])
    for goal in goals_out:
        if goal.get("priority") != "stretch" and depth_rank(goal.get("depth_shown")) < 3:
            return str(goal["id"])
    return str(goals_out[0]["id"]) if goals_out else ""


_CURIOSITY_IMPERATIVE = re.compile(
    r"^(?:compare|contrast|use|apply|classify|analyze|analyse|evaluate|identify|describe|explain|predict|name|list|state|"
    r"cite|support|demonstrate|show|trace|connect|distinguish|determine|interpret|examine|investigate|summarize|summarise|"
    r"synthesize|argue|defend|critique|justify|relate|check|test|solve|calculate|measure|draw|sketch|map|label|define|"
    r"recall|recognize|recognise|find|spot|notice|tell|give|write|create|build|choose|pick|match|sort)\s+",
    re.I,
)
_CURIOSITY_TASK_META = re.compile(
    r"^(?:a\s+different\s+detail\s+from|different\s+details\s+from|a\s+detail\s+from|details\s+from|"
    r"evidence\s+from|an\s+example\s+from|examples\s+from|information\s+from|a\s+quote\s+from|"
    r"the\s+events\s+told\s+in|the\s+details\s+of|the\s+roles\s+of|the\s+ideas\s+in)\s+",
    re.I,
)
_CURIOSITY_TRAILING_STOP = re.compile(
    r"(?:[\s,;:\-—]+|\b(?:and|or|but|the|a|an|of|in|on|to|for|with|from|by|at|as|that|which|who|such|like|about|into|between))+$",
    re.I,
)
_CURIOSITY_COMMON_LEAD = re.compile(
    r"^(The|A|An|This|That|These|Those|Each|Every|Both|Some|Many|Most|All|How|Why|What|When|Where|Whether|"
    r"Ancient|Modern|Early|Later|Classical|Operant|Unconditioned|Conditioned|Extinction|Opportunity|Productive|"
    r"Allocative|Repeated|Different|Common|Everyday|Daily|Major|Main|Key|Core|Basic|Simple|Real|Natural|"
    r"Pairing|Learning|Thinking|Believing|Assuming|Confusing|Mixing)\b"
)
_CURIOSITY_BAD_END = re.compile(
    r"(?:[,;:\-—…]|\b(?:and|or|but|the|a|an|of|in|on|to|for|with|from|by|at|as|that|which|such|like|about|into|between))\?$",
    re.I,
)
_CURIOSITY_LEAK = re.compile(
    r"\b(?:what should i know about|(?:about|behind|of)\s+(?:compare|use|apply|classify|identify|describe|explain|predict|name|list|cite|support|demonstrate)\b)",
    re.I,
)
_CURIOSITY_ANGLES = (
    "What's a surprising story or detail behind {phrase}?",
    "What do people often misunderstand about {phrase}?",
    "What's a real-life example that brings {phrase} to life?",
    "What's one hidden detail about {phrase} that most people miss?",
)
_MISCONCEPTION_LEAD = re.compile(
    r"^(?:students|learners|children|kids|people)\s+(?:often\s+|sometimes\s+)?(?:think|believe|assume|say)(?:\s+that)?\s+|"
    r"^(?:thinking|believing|assuming)\s+(?:that\s+)?",
    re.I,
)


def _lowercase_common_lead(phrase: str) -> str:
    return _CURIOSITY_COMMON_LEAD.sub(lambda m: m.group(1).lower(), phrase, count=1)


def _clean_curiosity_phrase(raw: object, max_len: int = 58) -> str:
    text = _SPACE.sub(" ", str(raw or "")).strip().rstrip(".?!")
    if not text:
        return ""
    for _ in range(3):
        prev = text
        text = _CURIOSITY_IMPERATIVE.sub("", text).strip()
        text = _CURIOSITY_TASK_META.sub("", text).strip()
        if text == prev:
            break
    text = re.sub(r"\s+(?:in an example|in your own words|with an example|to support your answer)$", "", text, flags=re.I).strip()
    if len(text) > max_len:
        # Prefer cutting cleanly before a comma, semicolon, or clause starter rather than mid-phrase.
        cut = text[:max_len]
        boundary = max(cut.rfind(","), cut.rfind(";"), cut.rfind(" — "), cut.rfind(" - "))
        if boundary >= 14:
            text = cut[:boundary].strip()
        else:
            text = re.sub(r"\s+\S*$", "", cut).strip()
    for _ in range(4):
        cleaned = _CURIOSITY_TRAILING_STOP.sub("", text).strip()
        if cleaned == text:
            break
        text = cleaned
    if len(text) < 4 or _CURIOSITY_IMPERATIVE.match(f"{text} "):
        return ""
    return _lowercase_common_lead(text)


def _as_clean_question(text: str, max_len: int = 112) -> str:
    cleaned = _SPACE.sub(" ", str(text or "")).strip()
    if not cleaned:
        return ""
    cleaned = re.sub(r"[,;:\-—]+\s*\??$", "", cleaned).strip()
    if not cleaned:
        return ""
    if not cleaned.endswith("?"):
        cleaned = cleaned.rstrip(".!") + "?"
    if len(cleaned) < 12 or len(cleaned) > max_len:
        return ""
    if _CURIOSITY_BAD_END.search(cleaned) or _CURIOSITY_LEAK.search(cleaned):
        return ""
    return cleaned


def _curiosity_from_outcome(text: str, angle_slot: int) -> str:
    cleaned = _SPACE.sub(" ", str(text or "")).strip().rstrip(".?!")
    if not cleaned:
        return ""
    if re.match(r"^name\s+", cleaned, re.I):
        rest = _clean_curiosity_phrase(re.sub(r"^name\s+", "", cleaned, flags=re.I))
        if rest:
            verb = "are" if re.search(r"\b(?:parts|ways|types|kinds|steps|causes|factors|gods|myths|events|rules|reasons|examples|features|elements|stages|four|three|two|five)\b", rest, re.I) or rest.endswith("s") else "is"
            return _as_clean_question(f"What {verb} {rest}")
    if re.match(r"^explain\s+(?:how|why|what|when|where)\b", cleaned, re.I):
        rest = re.sub(r"^explain\s+", "", cleaned, flags=re.I).strip()
        return _as_clean_question(f"Can you explain {rest}")
    if re.match(r"^predict\s+what\s+happens\b", cleaned, re.I):
        rest = re.sub(r"^predict\s+", "", cleaned, flags=re.I).strip()
        return _as_clean_question(rest[0].upper() + rest[1:])
    compare_match = re.match(r"^compare\s+(.+?)\s+(?:with|to)\s+(.+)$", cleaned, re.I)
    if compare_match:
        left = _clean_curiosity_phrase(compare_match.group(1), max_len=46)
        right_raw = compare_match.group(2).strip()
        if left and re.match(r"^(?:how|why|what)\b", right_raw, re.I):
            q = _as_clean_question(f"How does {left} connect to {right_raw}")
            if q:
                return q
        right = _clean_curiosity_phrase(right_raw, max_len=42)
        if left and right:
            q = _as_clean_question(f"How do {left} and {right} compare")
            if q:
                return q
        if left:
            return _as_clean_question(_CURIOSITY_ANGLES[angle_slot % len(_CURIOSITY_ANGLES)].format(phrase=left))
    use_purpose = re.match(
        r"^use\s+.+?\s+to\s+(?:explain|show|describe|illustrate|support|demonstrate)\s+(.+)$",
        cleaned,
        re.I,
    )
    if use_purpose:
        target = use_purpose.group(1).strip()
        if re.match(r"^(?:how|why|what)\b", target, re.I):
            q = _as_clean_question(f"Can you explain {target}")
            if q:
                return q
        phrase = _clean_curiosity_phrase(target)
        if phrase:
            return _as_clean_question(_CURIOSITY_ANGLES[angle_slot % len(_CURIOSITY_ANGLES)].format(phrase=phrase))
    such_as = re.search(r"\bsuch\s+as\s+(.+)$", cleaned, re.I)
    if such_as and re.match(r"^use\s+", cleaned, re.I):
        phrase = _clean_curiosity_phrase(such_as.group(1))
        if phrase:
            return _as_clean_question(_CURIOSITY_ANGLES[angle_slot % len(_CURIOSITY_ANGLES)].format(phrase=phrase))
    diff_match = re.search(r"\bdifference\s+between\s+(.+?)\s+and\s+(.+)$", cleaned, re.I)
    if diff_match:
        left = _clean_curiosity_phrase(diff_match.group(1), max_len=36)
        right = _clean_curiosity_phrase(diff_match.group(2), max_len=36)
        if left and right:
            q = _as_clean_question(f"What's the real difference between {left} and {right}")
            if q:
                return q
    phrase = _clean_curiosity_phrase(cleaned)
    if not phrase:
        return ""
    if re.match(r"^(?:how|why|what)\b", phrase, re.I):
        return _as_clean_question(f"Can you explain {phrase}")
    return _as_clean_question(_CURIOSITY_ANGLES[angle_slot % len(_CURIOSITY_ANGLES)].format(phrase=phrase))


def _curiosity_prompts(spec: dict, state: dict, node: KcNode | None) -> list[str]:
    from app.item_wonder import is_placeholder_question

    prompts: list[str] = []
    seen_norm: set[str] = set()
    used_stems: set[str] = set()
    angle_slot = 0

    def add(raw: str, *, stem_key: str = "") -> bool:
        q = _as_clean_question(raw)
        if not q:
            return False
        folded = q.casefold()
        if folded in seen_norm:
            return False
        stem = stem_key or " ".join(folded.split()[:3])
        if stem in used_stems:
            return False
        seen_norm.add(folded)
        used_stems.add(stem)
        prompts.append(q)
        return True

    # 1. Live tutor-authored curiosity questions on this turn.
    for button in state.get("buttons") or []:
        if not isinstance(button, dict) or button.get("intent") != "wonder":
            continue
        label = str(button.get("label") or "").strip()
        if "?" in label and not is_placeholder_question(label):
            add(label)
        if len(prompts) >= 3:
            return prompts

    # 2. Authored topic curiosity hooks (already stored in existing specs).
    for hook in spec.get("hooks") or []:
        text = _SPACE.sub(" ", str(hook or "")).strip()
        if not text:
            continue
        if text.endswith("?"):
            add(text)
        elif len(text) <= 78:
            add(f"What's the story behind this: {text.rstrip('.!')}", stem_key="hook-story")
        if len(prompts) >= 3:
            return prompts

    # 3. Topic big question.
    big_q = str(spec.get("big_question") or "").strip()
    if big_q:
        add(big_q)
    if len(prompts) >= 3:
        return prompts

    # 4. Concrete subject-matter key items (leave one slot for a misconception if available).
    used_key_phrases: set[str] = set()
    for raw_item in spec.get("key_items") or []:
        if len(prompts) >= 2:
            break
        phrase = _clean_curiosity_phrase(key_item_text(raw_item))
        if not phrase or phrase.casefold() in used_key_phrases:
            continue
        template = _CURIOSITY_ANGLES[angle_slot % len(_CURIOSITY_ANGLES)]
        if add(template.format(phrase=phrase), stem_key=f"angle-{angle_slot % len(_CURIOSITY_ANGLES)}"):
            used_key_phrases.add(phrase.casefold())
            angle_slot += 1

    # 5. Myth-busting curiosity from authored subject-matter misconceptions.
    for outcome in _outcomes(spec):
        for misconception in outcome.get("misconceptions") or []:
            raw_m = misconception.get("text") if isinstance(misconception, dict) else misconception
            text = _SPACE.sub(" ", str(raw_m or "")).strip().rstrip(".?!")
            text = _MISCONCEPTION_LEAD.sub("", text).strip()
            if 10 <= len(text) <= 74:
                text = _lowercase_common_lead(text)
                if add(f"Wait — is it actually true that {text}", stem_key="misconception"):
                    break
        if len(prompts) >= 3:
            return prompts

    # 5b. Fill any remaining slot from unused key items.
    for raw_item in spec.get("key_items") or []:
        if len(prompts) >= 3:
            return prompts
        phrase = _clean_curiosity_phrase(key_item_text(raw_item))
        if not phrase or phrase.casefold() in used_key_phrases:
            continue
        template = _CURIOSITY_ANGLES[angle_slot % len(_CURIOSITY_ANGLES)]
        if add(template.format(phrase=phrase), stem_key=f"angle-{angle_slot % len(_CURIOSITY_ANGLES)}"):
            used_key_phrases.add(phrase.casefold())
            angle_slot += 1

    # 6. Clean subject extraction from outcomes if still below 3 prompts.
    for outcome in _outcomes(spec):
        if len(prompts) >= 3:
            break
        q = _curiosity_from_outcome(_sentence(outcome), angle_slot)
        if q and add(q):
            angle_slot += 1

    # 7. Topic-grounded fallback if fewer than 2 prompts exist.
    topic_title = _SPACE.sub(" ", str(getattr(node, "title", "") or "")).strip()
    if len(prompts) < 2 and topic_title:
        add(f"What's a surprising story or real-world detail about {topic_title}", stem_key="topic-fallback")

    return prompts[:3]


def _pathway_out(
    state: dict,
    spec: dict,
    goals_out: list[dict],
    active_goal_id: str,
    *,
    completed: bool,
    has_open_check: bool,
) -> dict:
    pathway = pathway_summary(state, spec)
    next_steps: list[dict] = []
    if not completed and not has_open_check and goals_out:
        by_id = {str(goal["id"]): goal for goal in goals_out if goal.get("id")}
        finish_rank = pathway["finish_rank"]
        if pathway["all_core_met"]:
            stretch = pathway["next_stretch"]
            if stretch:
                stretch_rank = depth_rank(stretch)
                target = by_id.get(active_goal_id)
                if not target or target.get("priority") == "stretch" or depth_rank(target.get("depth_shown")) >= stretch_rank:
                    target = next(
                        (
                            g
                            for g in goals_out
                            if g.get("priority") != "stretch" and depth_rank(g.get("depth_shown")) < stretch_rank
                        ),
                        None,
                    )
                if target:
                    lbl = depth_label(stretch)
                    sub = depth_subtitle(stretch)
                    article = "an" if stretch == "expert" else "a"
                    next_steps = [
                        {
                            "kind": "coach",
                            "label": f"Stretch to {lbl}: {sub}",
                            "prompt": _reach_prompt(stretch, target["text"]),
                            "intent": "deeper",
                            "item_id": target["id"],
                            "depth": stretch,
                        },
                        {
                            "kind": "check",
                            "label": f"Try {article} {lbl} check",
                            "prompt": _check_prompt(stretch, target["text"]),
                            "intent": "check",
                            "item_id": target["id"],
                            "depth": stretch,
                        },
                    ]
        else:
            target = by_id.get(active_goal_id)
            if not target or target.get("priority") == "stretch" or depth_rank(target.get("depth_shown")) >= finish_rank:
                target = next(
                    (
                        g
                        for g in goals_out
                        if g.get("priority") != "stretch" and depth_rank(g.get("depth_shown")) < finish_rank
                    ),
                    goals_out[0],
                )
            shown_rank = depth_rank(target.get("depth_shown"))
            next_word = depth_word(min(shown_rank + 1, 3))
            if next_word:
                lbl = depth_label(next_word)
                sub = depth_subtitle(next_word)
                article = "an" if next_word == "expert" else "a"
                coach_label = f"Start {lbl}: {sub}" if next_word == "basic" else f"Level up to {lbl}: {sub}"
                next_steps = [
                    {
                        "kind": "coach",
                        "label": coach_label,
                        "prompt": _reach_prompt(next_word, target["text"]),
                        "intent": "deeper",
                        "item_id": target["id"],
                        "depth": next_word,
                    },
                    {
                        "kind": "check",
                        "label": f"Try {article} {lbl} check",
                        "prompt": _check_prompt(next_word, target["text"]),
                        "intent": "check",
                        "item_id": target["id"],
                        "depth": next_word,
                    },
                ]
    return {
        "all_core_met": pathway["all_core_met"],
        "next_stretch": pathway["next_stretch"],
        "active_goal_id": active_goal_id,
        "next_steps": next_steps,
    }


def _last_tutor_line(messages: list) -> str:
    for message in reversed(messages or []):
        role = message.get("role") if isinstance(message, dict) else getattr(message, "role", "")
        content = message.get("content") if isinstance(message, dict) else getattr(message, "content", "")
        if role == "assistant" and str(content or "").strip():
            return str(content)
    return ""


def _show_me_suggestions(spec: dict, state: dict, node: KcNode | None, messages: list) -> list[dict]:
    """Zero to four figures this lesson can draw, then a free-edit choice."""
    from app.course_maps import check_course_maps

    suggestions: list[dict] = []
    seen: set[str] = set()

    def add(label: str, text: str) -> None:
        folded = label.casefold()
        if folded in seen or len(suggestions) >= 4:
            return
        seen.add(folded)
        suggestions.append({"label": label, "text": text, "intent": "show"})

    maps = check_course_maps(state.get("maps"))
    last = _last_tutor_line(messages).casefold()
    active_id = str(state.get("active_goal_id") or "")
    outcome = ""
    for item in spec.get("outcomes") or []:
        if isinstance(item, dict) and (not active_id or str(item.get("id") or "") == active_id):
            outcome = str(item.get("text") or item.get("statement") or "")
            if active_id:
                break
    blob = " ".join(
        [
            str(spec.get("big_question") or ""),
            outcome,
            str(getattr(node, "title", "") or ""),
            str(getattr(node, "description", "") or ""),
            " ".join(str(item.get("text") if isinstance(item, dict) else item) for item in (spec.get("key_items") or [])),
            last,
        ]
    ).casefold()

    for stored in maps:
        add(f"Show the {stored['title']} map", f"Show the {stored['title']} map.")
        named = next((place for place in stored["places"] if place["label"].casefold() in last), None)
        if named:
            add(f"Highlight {named['label']}", f"Show the {stored['title']} map and highlight {named['label']}.")
        elif stored["places"]:
            place = stored["places"][0]
            add(f"Highlight {place['label']}", f"Show the {stored['title']} map and highlight {place['label']}.")

    if re.search(r"\b(timeline|order in time|in order|sequence|dated|july crisis|chronolog)\b", blob):
        topic = "the July Crisis" if "july" in blob else (getattr(node, "title", None) or "this lesson")
        add(f"Show a timeline of {topic}", f"Show a timeline of {topic}.")
    if re.search(r"\b(demand and supply|money market|loanable funds|foreign exchange|money-market)\b", blob):
        add("Show a demand and supply graph", "Show a demand and supply graph.")
    if re.search(r"\b(production possibilities|ppc)\b", blob):
        add("Show a production possibilities curve", "Show a production possibilities curve.")
    if re.search(r"\b(aggregate demand|aggregate supply|ad-as|ad–as|adas)\b", blob):
        add("Show an AD-AS graph", "Show an AD-AS graph.")
    if re.search(r"\b(compare|contrast|difference between)\b", blob) and len(suggestions) < 4:
        add("Show a comparison", "Show a comparison of the two sides of this idea.")
    if re.search(r"\b(steps|quantit|percent|share)\b", blob) and len(suggestions) < 4:
        add("Show the steps", "Show the steps in this idea.")

    suggestions = suggestions[:4]
    suggestions.append(
        {
            "label": "I'll ask to see something else",
            "text": "",
            "intent": "show",
            "free_edit": True,
        }
    )
    return suggestions


def _session_video_links(node: KcNode | None) -> list[str]:
    if node is None:
        return []
    return stored_video_links(getattr(node, "video_links", None))


def item_session_out(db: Session, session: KcSession) -> dict:
    from app.kc import _node_or_404, _session_messages, _student_or_404, _tutor_meta_dict, resolve_active_profile

    node = _node_or_404(db, session.kc_id)
    student = _student_or_404(db, session.student_id)
    profile = resolve_active_profile(db, session=session, student=student)
    messages = _session_messages(db, session)
    spec = session_spec(session, node)
    state = _state(session)
    goal = db.get(KcGoal, session.goal_id)
    session_maps(session, goal, spec, persist=True, state=state)
    goals_out = []
    core_total = 0
    core_shown = 0
    evidence_total = 0
    evidence_done = 0
    retry_ids = []
    finish = finish_depth_of(spec)
    finish_rank = depth_rank(finish)
    for item in _outcomes(spec):
        goal_id = str(item.get("id") or "")
        row = (state.get("goals") or {}).get(goal_id) or {}
        priority = str(row.get("priority") or item.get("priority") or "core")
        shown = depth_word(row.get("depth_shown") or row.get("level_shown"))
        shown_rank = depth_rank(shown)
        helped = bool(row.get("depth_help"))
        evidence = []
        for rank, word in ((1, "basic"), (2, "deeper"), (3, "expert")):
            if rank > finish_rank:
                continue
            if shown_rank >= rank:
                ev_state = "with_help" if (helped and shown_rank == rank) else "done"
            else:
                ev_state = "open"
            evidence.append({"kind": word, "label": depth_subtitle(word), "state": ev_state})
            if priority == "core":
                evidence_total += 1
                if ev_state != "open":
                    evidence_done += 1
        status = str(row.get("status") or "not_yet")
        if priority == "core":
            core_total += 1
            if status in {"shown", "shown_with_help"}:
                core_shown += 1
            if status == "shown_with_help":
                retry_ids.append(goal_id)
        goals_out.append(
            {
                "id": goal_id,
                "text": _sentence(item),
                "priority": priority,
                "status": status,
                "depth_shown": shown,
                "depth_label": depth_label(shown) if shown else "Not yet",
                "depth_hints": _depth_hints(item),
                "evidence": evidence,
                "child_view": str(row.get("child_view") or ""),
            }
        )
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    open_id = state.get("open_check_id")
    open_check = None
    if open_id and session.status != "completed" and isinstance(checks.get(open_id), dict):
        check = checks[open_id]
        if not check.get("answered_seq") and not check.get("dismissed"):
            open_check = {
                "id": open_id,
                "question": check.get("question") or "",
                "options": list(check.get("options") or []),
                "item_ids": list(check.get("item_ids") or []),
                "depth": depth_word(check.get("depth")) or "basic",
            }
    last_check = None
    answered = [check for check in checks.values() if isinstance(check, dict) and check.get("answered_seq")]
    if answered:
        last_id, check = max(
            ((key, value) for key, value in checks.items() if isinstance(value, dict) and value.get("answered_seq")),
            key=lambda item: int(item[1].get("answered_seq") or 0),
        )
        last_check = {
            "id": last_id,
            "question": check.get("question") or "",
            "options": list(check.get("options") or []),
            "item_ids": list(check.get("item_ids") or []),
            "depth": depth_word(check.get("depth")) or "basic",
            "picked_index": check.get("picked_index"),
            "correct": bool(check.get("correct")),
            "correct_index": check.get("key_index"),
            "counted": "void" if check.get("void") else "yes",
            "sureness": str(check.get("sureness") or ""),
            "answered_seq": int(check.get("answered_seq") or 0),
        }
    active_goal_id = _active_goal_id(state, spec, goals_out, open_check)
    pathway_out = _pathway_out(
        state,
        spec,
        goals_out,
        active_goal_id,
        completed=session.status == "completed",
        has_open_check=open_check is not None,
    )
    signals = state.get("signals") if isinstance(state.get("signals"), dict) else {}
    items = {
        "big_question": spec.get("big_question") or "",
        "curiosity_prompts": _curiosity_prompts(spec, state, node),
        "show_me": _show_me_suggestions(spec, state, node, messages),
        "finish_depth": finish_depth_of(spec),
        "active_goal_id": active_goal_id,
        "pathway": pathway_out,
        "goals": goals_out,
        "core_total": core_total,
        "core_shown": core_shown,
        "evidence_total": evidence_total,
        "evidence_done": evidence_done,
        "buttons": list(state.get("buttons") or []),
        "signals": [
            {"key": "own_words_turns", "label": "Explained in your own words", "value": int(signals.get("own_words_turns") or 0)},
            {"key": "questions_asked", "label": "Questions you asked", "value": int(signals.get("questions_asked") or 0)},
            {"key": "sure_and_right", "label": "Sure and right", "value": int(signals.get("sure_and_right") or 0)},
            {"key": "hints_used", "label": "Hints used", "value": int(signals.get("hints_used") or 0)},
            {"key": "first_try_checks", "label": "First-try checks", "value": int(signals.get("first_try_checks") or 0)},
        ],
        "strength_line": "",
        "notes": list(state.get("notes") or []),
        "ready_to_close": bool(state.get("ready_to_close")),
        "retry_goal_ids": retry_ids if state.get("ready_to_close") else [],
        "wonders": [],
        "offered_wonder": state.get("offered_wonder"),
    }
    from app.item_wonder import list_wonders

    goal = db.get(KcGoal, session.goal_id)
    if goal is not None:
        items["wonders"] = [
            {"id": row["id"], "text": row["text"], "source": row["source"], "status": row["status"]}
            for row in list_wonders(db, session.student_id, goal.id)
        ]
    if open_check is not None:
        items["open_check"] = open_check
    if last_check is not None:
        items["last_check"] = last_check
    if session.status == "completed":
        items["finished"] = {
            "verdict": session.verdict,
            "goals": [
                {
                    "id": goal["id"],
                    "text": goal["text"],
                    "status": goal["status"],
                    "level_shown": int(((state.get("goals") or {}).get(goal["id"]) or {}).get("level_shown") or 0),
                    "depth_shown": depth_word(((state.get("goals") or {}).get(goal["id"]) or {}).get("depth_shown")),
                    "depth_label": depth_label(((state.get("goals") or {}).get(goal["id"]) or {}).get("depth_shown")),
                    "child_view": goal["child_view"],
                }
                for goal in goals_out
            ],
        }
        from app.item_memory import kept_from_lesson

        items["finished"]["kept"] = kept_from_lesson(session)
        from app.models import LearnerCourseState

        course_row = db.scalar(
            select(LearnerCourseState).where(
                LearnerCourseState.student_id == session.student_id,
                LearnerCourseState.goal_id == session.goal_id,
            )
        )
        summary = course_row.course_summary if course_row is not None and isinstance(course_row.course_summary, dict) else {}
        if summary.get("child"):
            items["finished"]["course_summary"] = str(summary.get("child") or "")
    redirect = db.get(KcNode, session.redirect_kc_id) if session.redirect_kc_id else None
    needs_speech = session.status == "in_progress" and not any(message.role == "assistant" for message in messages)
    return {
        "id": str(session.id),
        "student_id": str(session.student_id),
        "tutor_model": effective_child_profile(student)["tutor_model"],
        "course_id": str(session.goal_id),
        "kc_id": str(session.kc_id),
        "code": node.code if node else "",
        "title": node.title if node else "",
        "kc_type": node.kc_type if node else None,
        "recipe": "item_walk",
        "step": 0,
        "step_label": "",
        "status": session.status,
        "score": session.score,
        "revision": int(session.revision or 0),
        "scoring_version": 2,
        "verdict": session.verdict if session.status == "completed" else None,
        "end_card": session.close_end_card if session.status == "completed" else None,
        "graph2_judge_status": str(getattr(session, "graph2_judge_status", "none") or "none"),
        "actions": None,
        "block_id": None,
        "topic_index": 0,
        "needs_speech": needs_speech,
        "choice": None,
        "active_block_card": None,
        "session_overlay": session.session_overlay if isinstance(session.session_overlay, dict) else {},
        "redirect": None
        if redirect is None
        else {"id": str(redirect.id), "code": redirect.code, "title": redirect.title},
        "messages": [_message_out(message) for message in messages],
        "map_outlines": session_map_outlines(session, state),
        "video_links": _session_video_links(node),
        **_tutor_meta_dict(profile),
        "items": items,
        "completion_pct": 100 if session.status == "completed" else (round(100 * core_shown / core_total) if core_total else 0),
        "stage_completion_pct": (
            100
            if session.status == "completed"
            else (
                round(100 * evidence_done / evidence_total)
                if evidence_total
                else (round(100 * core_shown / core_total) if core_total else 0)
            )
        ),
    }


def item_prompt_for(db: Session, session: KcSession, pending_answer: str = "") -> dict:
    from app.kc import _course_or_404, _node_or_404, _student_or_404, resolve_active_profile
    from app.session_overlay import overlay_tutor_config, student_for_overlay

    learner = _student_or_404(db, session.student_id)
    student = learner
    goal = _course_or_404(db, session.goal_id)
    node = _node_or_404(db, session.kc_id)
    profile = resolve_active_profile(db, session=session, student=learner)
    overlay = session.session_overlay if isinstance(session.session_overlay, dict) else None
    if overlay:
        student = student_for_overlay(learner, overlay)
    messages = _messages(db, session)
    state = _state(session)
    spec = session_spec(session, node, persist=True, state=state)
    session_maps(session, goal, spec, persist=True, state=state)
    opening = not any(message.role == "assistant" for message in messages)
    last_check = None
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    answered = [(key, check) for key, check in checks.items() if isinstance(check, dict) and check.get("answered_seq")]
    if answered:
        last_check = max(answered, key=lambda item: int(item[1].get("answered_seq") or 0))[1]
    wonders = [row["text"] for row in __import__("app.item_wonder", fromlist=["wonders_for_open"]).wonders_for_open(db, learner, goal, node)]
    from app.item_memory import refresh_parent_priorities, remember_lines

    state = refresh_parent_priorities(db, learner, goal, node, state)
    _save(session, state)
    extra_notes = []
    asked_for_check = _explicit_check_request(state)
    if (state.get("help_now") or state.get("memory_stuck_now")) and not asked_for_check:
        extra_notes.append("The child needs help now. Give a hint or another explanation. Do not open a new same-layer quiz.")
    elif asked_for_check and (state.get("help_now") or state.get("memory_stuck_now")):
        extra_notes.append("The child asked for a check. Attach the requested quick check. A hint can wait until after that card.")
    if (state.get("help_now") or state.get("memory_stuck_now")) and state.get("memory_what_works") and not asked_for_check:
        extra_notes.append(f"Try this kind of help first: {state.get('memory_what_works')}")
    bundle = build_tutor_prompt(
        student=student,
        profile=profile,
        node=node,
        goal=goal,
        state=state,
        messages=messages,
        pending_answer=pending_answer,
        safety=read_ai_safety(db),
        frozen_tutor_note="",
        opening=opening,
        intent=str(state.get("last_intent") or ""),
        last_check=last_check,
        notes=[*steering_notes(state, spec, done_rule_of(goal)), *overlay_lesson_notes(session, profile), *extra_notes],
        wonders=[],
        spec=spec,
        remember=remember_lines(db, learner, goal, node, session, state, wonders),
    )
    bundle["recipe"] = session.recipe
    bundle["step"] = 0
    bundle["step_label"] = ""
    tutor_model = effective_child_profile(student)["tutor_model"]
    bundle["tutor_model"] = tutor_model
    bundle["model"] = tutor_model
    del overlay_tutor_config
    return bundle


def overlay_lesson_notes(session: KcSession, profile) -> list[str]:
    """This chat's depth and teaching levers, for the next goals-lesson turn."""
    from app.item_voice import _explanation_depth_line
    from app.session_overlay import overlay_tutor_config
    from app.tutor_profile import effective_kc_tutor_config

    overlay = session.session_overlay if isinstance(session.session_overlay, dict) else None
    cfg = overlay_tutor_config(effective_kc_tutor_config(profile), overlay or {})
    over = cfg.get("overarching") if isinstance(cfg.get("overarching"), dict) else {}
    try:
        depth = int(over.get("explanation_depth", 4) or 4)
    except (TypeError, ValueError):
        depth = 4
    depth = min(5, max(1, depth))
    notes = [_explanation_depth_line(depth)]
    stay = str(over.get("stay_on_course") or "brief_answer_then_return")
    praise = str(over.get("encouragement_style") or "process_praise")
    check_in = str(over.get("check_in_prompt_style") or "questions_or_elaborate")
    stay_lines = {
        "strict": "Stay on this lesson. Do not follow a side question.",
        "brief_answer_then_return": "If the child asks a side question, answer briefly and return to the lesson.",
        "exploratory": "If the child asks a side question, you may follow it for a turn, then return to the lesson.",
    }
    praise_lines = {
        "process_praise": "When the child does well, name the move they made.",
        "matter_of_fact_confirm": "When the child does well, confirm it plainly.",
        "minimal": "When the child does well, stay quiet about the praise.",
    }
    check_lines = {
        "questions_or_elaborate": "Before you finish an explanation, ask if they have questions or want more.",
        "curiosity_invitation": "Before you finish an explanation, ask what they wonder.",
        "brief_ready_check": "Before you finish an explanation, ask if they are ready to go on.",
    }
    if stay in stay_lines:
        notes.append(stay_lines[stay])
    if praise in praise_lines:
        notes.append(praise_lines[praise])
    if check_in in check_lines:
        notes.append(check_lines[check_in])
    return notes


def _answered_checks_for(state: dict, goal_id: str) -> list[dict]:
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    rows = []
    for check in checks.values():
        if not isinstance(check, dict) or not check.get("answered_seq"):
            continue
        if goal_id in [str(item) for item in (check.get("item_ids") or [])]:
            rows.append(check)
    return rows


def steering_notes(state: dict, spec: dict, rule: dict) -> list[str]:
    notes: list[str] = []
    texts = {str(item.get("id") or ""): _sentence(item) for item in _outcomes(spec)}
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    finish = finish_depth_of(spec)
    pathway = pathway_summary(state, spec)
    intent = str(state.get("last_intent") or "")
    requested = depth_word(state.get("last_requested_depth"))
    if intent == "deeper" and pathway["early_tap"] is not None:
        tap = pathway["early_tap"]
        shown_txt = depth_label(tap["shown_word"]) if tap["shown_word"] else "Not yet"
        found = tap["foundation"]
        notes.append(
            f"The learner tapped {depth_label(tap['requested'])} early on '{tap['label']}' while at {shown_txt}. "
            f"Do not jump straight to {depth_label(tap['requested'])}. First teach the {depth_label(found)} ({depth_subtitle(found)}) foundation. Do not open a quiz card on this turn, and do not tell the learner to try a card. Leave one next step."
        )
    elif intent == "deeper" and requested:
        notes.append(
            f"The learner asked to reach {depth_label(requested)} ({depth_subtitle(requested)}). Teach the {depth_label(requested)} layer on the named outcome. Do not stop at a lower layer already shown. Do not open a quiz card on this turn, and do not tell the learner to try a card. Leave one next step."
        )
    elif intent == "deeper":
        notes.append(
            "The learner asked to get deeper. Teach more of the next layer: more of the topic, the connections, and a wider use. Do not repeat the high-level picture. Do not open a quiz on this turn unless they also asked to be quizzed. Do not tell the learner to try a card. Then probe for understanding. Leave one next step."
        )
    elif intent == "check" and pathway["early_tap"] is not None:
        tap = pathway["early_tap"]
        shown_txt = depth_label(tap["shown_word"]) if tap["shown_word"] else "Not yet"
        found = tap["foundation"]
        notes.append(
            f"The learner requested a {depth_label(tap['requested'])} challenge early on '{tap['label']}' while at {shown_txt}. "
            f"Do not jump straight to {depth_label(tap['requested'])}. Attach one quick {depth_label(found)} ({depth_subtitle(found)}) foundation check first before stepping up."
        )
    elif intent == "check" and requested:
        req = pathway["requested"]
        target_label = req["label"] if req else "the named outcome"
        if requested == "expert":
            notes.append(
                f"The learner asked for an Expert ({depth_subtitle('expert')}) quick check on '{target_label}'. "
                "Attach a quick_check with depth='expert' and purpose='new_case' that tests a boundary condition, exception, edge case, trade-off, or misconception rebuttal — never a bare definition or recall question."
            )
        elif requested == "deeper":
            notes.append(
                f"The learner asked for a Deeper ({depth_subtitle('deeper')}) explanation on '{target_label}'. "
                "Ask them to explain or use the idea in their own words. Do not attach another recognition quiz. "
                "If they tap Quiz me again, say a sentence is needed, or open a different check on another unfinished outcome."
            )
        else:
            notes.append(
                f"The learner asked for a Basic ({depth_subtitle('basic')}) quick check on '{target_label}'. "
                "Attach a quick_check with depth='basic' covering the main idea clearly."
            )
    if intent == "show":
        notes.append(
            "The learner asked to see a figure. Attach the matching diagram on this turn if it is allowed on this lesson. Keep every diagram label at most 32 characters. Name the same parts in the reply, and do not open a quiz on this turn unless the learner also asked to be quizzed."
        )
    if intent == "move_on":
        notes.append(
            "The learner asked to move on to the next key success outcome. Teach that next outcome. Leave the outcome they left at the depth already shown. Do not open another same-layer quiz on the outcome they left."
        )
    if intent == "again":
        notes.append("The learner asked you to say it another way. Explain the current layer another way. Do not open a quiz.")
    if intent == "stuck" and not state.get("open_check_id"):
        notes.append("The learner is stuck. Give a small hint toward the missing connection, why, or use. Do not open a new same-layer quiz.")
    if state.get("ready_to_close") and intent != "retry":
        next_stretch = pathway["next_stretch"]
        if next_stretch:
            notes.append(
                f"Every must-have outcome has met the finish depth ({depth_label(finish)}). Tell the learner they hit the goal and can finish now, or optionally try for {depth_label(next_stretch)} ({depth_subtitle(next_stretch)}). Never push {depth_label(next_stretch)} if they choose to stop."
            )
        else:
            notes.append(
                "Every must-have outcome has reached Expert. Celebrate full mastery in one or two sentences; no higher depth exists."
            )
    if state.get("open_check_id"):
        notes.append("A quick check is open. Do not ask another.")
    for unlocked in pathway["just_unlocked"]:
        if unlocked["below_finish"] and unlocked["next_word"]:
            next_lbl = depth_label(unlocked["next_word"])
            notes.append(
                f"Outcome '{unlocked['label']}' just unlocked {depth_label(unlocked['depth'])} (below finish depth {depth_label(finish)}). Celebrate in one sentence and proactively launch the {next_lbl} ({depth_subtitle(unlocked['next_word'])}) bridge now without waiting for a pill tap."
            )
    for goal_id, row in goals.items():
        if not isinstance(row, dict):
            continue
        label = texts.get(goal_id, "this outcome")
        shown = depth_rank(row.get("depth_shown") or row.get("level_shown"))
        need = depth_rank(finish)
        answered = _answered_checks_for(state, goal_id)
        if shown < need:
            next_word = depth_word(shown + 1) or "basic"
            notes.append(
                f"Outcome '{label}' is at {depth_label(shown) if shown else 'Not yet'}. Teach the broader {depth_label(next_word)} ({depth_subtitle(next_word)}) layer next: more of the topic, the connections, and a wider use. Then probe for that understanding."
            )
        elif shown < 3 and state.get("ready_to_close"):
            next_word = depth_word(shown + 1)
            notes.append(
                f"Outcome '{label}' can optionally stretch to {depth_label(next_word)} ({depth_subtitle(next_word)}) if the learner asks. Teach that next rung only when invited; never skip Deeper and never push it."
            )
        if answered and answered[-1].get("correct") is True:
            notes.append(
                f"A correct check on '{label}' is already recorded. Do not offer another check on that outcome at the same layer. Teach or probe the missing connection, why, or use."
            )
        if len(answered) >= 2:
            notes.append(
                f"The learner has already had two checks on '{label}'. Teach or ask an open question. Do not attach a third similar check."
            )
        if int(row.get("misses") or 0) >= 2:
            notes.append(f"The learner has missed outcome '{label}' twice. Teach it another way before checking again.")
        if int(row.get("own_words_rejects") or 0) >= 2:
            notes.append(
                f"The last typed answers on '{label}' stayed thin. Name the missing connection or use, and ask for that. Do not offer another best-explanation quiz of the same definitions."
            )
    if int(state.get("explain_streak") or 0) >= 2:
        notes.append("You have explained twice in a row. Ask the learner to do something now.")
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    answered_all = [check for check in checks.values() if isinstance(check, dict) and check.get("answered_seq")]
    if answered_all:
        last = max(answered_all, key=lambda item: int(item.get("answered_seq") or 0))
        if last.get("sureness") == "certain" and last.get("correct") is False:
            notes.append("The learner was certain and wrong. Be kind, and ask how they know.")
    left = int(state.get("quiz_left") or 0)
    if left > 0:
        notes.append(
            f"The learner asked for quiz questions on this subject. {left} unique question(s) still need to be asked. Each question must be new and stay on this subject. After a marked check, if questions remain, attach the next unique check."
        )
    if int(state.get("wonder_turns_used") or 0) >= int(rule.get("wonder_turns") or 2):
        notes.append("The curiosity budget is used. Save new side questions to the Wonder Jar.")
    if int(state.get("child_turns") or 0) >= int(rule.get("turn_box") or 30):
        notes.append("This has been a long session. Offer to pause.")
    return notes[:16]


def validate_buttons(raw: object, state: dict, spec: dict, reading_level: str) -> list[dict]:
    limit = 24 if reading_level in {"emerging", "early_fluent"} else 32
    open_id = state.get("open_check_id")
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    answer = ""
    if open_id and isinstance(checks.get(open_id), dict):
        check = checks[open_id]
        options = check.get("options") if isinstance(check.get("options"), list) else []
        key = int(check.get("key_index") or 0)
        if 0 <= key < len(options):
            answer = str(options[key])
    kept: list[dict] = []
    goal_ids = {str(item.get("id") or "") for item in _outcomes(spec) if item.get("id")}
    for index, item in enumerate(raw if isinstance(raw, list) else [], start=1):
        if not isinstance(item, dict) or len(kept) >= _MAX_BUTTONS:
            continue
        intent = str(item.get("intent") or "")
        if intent == "explain":
            intent = "again"
        label = str(item.get("label") or "").strip()
        if len(label) > limit:
            if intent == "check":
                label = "Quiz me on this"
            elif intent == "deeper":
                label = "I want to dig deeper"
            elif intent == "wonder":
                label = "I have a question"
            else:
                label = label[:limit].rstrip()
        if intent not in _BUTTON_INTENTS or not (2 <= len(label) <= limit):
            continue
        if answer and _contains(label, answer):
            continue
        item_id = str(item.get("item_id") or "")
        if item_id and item_id not in goal_ids:
            continue
        if intent in _NAMED_BUTTON_INTENTS and item_id not in goal_ids:
            continue
        kept.append({"id": f"b{index}", "label": label, "intent": intent, "item_id": item_id})
    return kept


CHECK_COULD_NOT_OPEN = "I could not open that check. Type a sentence that answers the question."
WALKTHROUGH_NO_CARD = "Here is the idea in another way. Tell me in a sentence what you understand."
SAFE_CHECK_REPLY = "Choose the option that fits best."
_ASKS_TO_CHOOSE = re.compile(
    r"\b(?:choose|pick|select)\b.{0,48}\b(?:option|answer|choice)s?\b|\bwhich (?:option|answer|choice)\b|\bchoose one\b",
    re.I,
)
_PROMISES_CARD = re.compile(
    r"\btry the card\b|\bon the card\b|\bfrom the card\b|\bquick[- ]check card\b|\bchoose from the card\b|\bpick from the card\b",
    re.I,
)
_NO_CARD_INTENTS = {"deeper", "move_on", "again", "stuck"}


def reply_asks_to_choose(reply: str) -> bool:
    return bool(_ASKS_TO_CHOOSE.search(str(reply or "")))


def reply_promises_card(reply: str) -> bool:
    return bool(_PROMISES_CARD.search(str(reply or "")))


def _explicit_check_request(state: dict) -> bool:
    intent_now = str(state.get("last_intent") or "")
    return intent_now in {"check", "retry", "dispute"} or int(state.get("quiz_left") or 0) > 0


def _without_missing_card(reply: str) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", str(reply or "").strip())
    kept = [
        sentence
        for sentence in sentences
        if sentence and not reply_promises_card(sentence) and not reply_asks_to_choose(sentence)
    ]
    return " ".join(kept).strip()


def inspect_quick_check(raw: object, reply: str, state: dict, spec: dict, earlier_texts: list[str]) -> tuple[dict | None, str]:
    """Return a kept check, or None plus the reason a present check was refused."""
    if not isinstance(raw, dict) or not raw.get("present"):
        return None, ""
    if state.get("open_check_id"):
        return None, "check_already_open"
    question = str(raw.get("question") or "").strip()
    options = [str(option).strip() for option in (raw.get("options") or []) if str(option).strip()]
    if not (8 <= len(question) <= 240):
        return None, "question_length"
    if len(options) not in {3, 4}:
        return None, "option_count"
    if any(len(option) > 120 for option in options):
        return None, "option_length"
    if len({_norm(option) for option in options}) != len(options):
        return None, "duplicate_options"
    if any("all of the above" in _norm(option) or "none of the above" in _norm(option) for option in options):
        return None, "all_or_none_option"
    if any(_norm(question) == _norm(text) for text in earlier_texts):
        return None, "question_copied_earlier_line"
    try:
        correct_index = int(raw.get("correct_index"))
    except (TypeError, ValueError):
        return None, "correct_index"
    if not 0 <= correct_index < len(options):
        return None, "correct_index"
    if _norm(raw.get("answer_text")) != _norm(options[correct_index]):
        return None, "answer_text_mismatch"
    if _contains(reply, options[correct_index]):
        return None, "reply_gave_away_answer"
    goal_ids = {str(item.get("id") or "") for item in _outcomes(spec) if item.get("id")}
    item_ids = [str(item) for item in (raw.get("item_ids") or []) if str(item) in goal_ids]
    if not item_ids:
        return None, "unknown_outcome"
    purpose = str(raw.get("purpose") or "recall")
    if purpose not in {"recall", "best_explanation", "new_case"}:
        purpose = "recall"
    if purpose == "new_case" and not is_new_case(question, earlier_texts):
        purpose = "recall"
    goal = next((item for item in _outcomes(spec) if str(item.get("id") or "") == item_ids[0]), None)
    depth = check_shown_depth(question, options[correct_index], raw.get("depth"), goal if isinstance(goal, dict) else None, purpose)
    return {
        "item_ids": item_ids,
        "purpose": purpose,
        "depth": depth,
        "question": question,
        "options": options,
        "answer_text": options[correct_index],
        "why": str(raw.get("why") or ""),
        "correct_index": correct_index,
    }, ""


def validate_quick_check(raw: object, reply: str, state: dict, spec: dict, earlier_texts: list[str]) -> dict | None:
    kept, _reason = inspect_quick_check(raw, reply, state, spec, earlier_texts)
    return kept


def _answered_depth_blocks(state: dict, valid: dict) -> str:
    goal_id = str((valid.get("item_ids") or [""])[0])
    answered = _answered_checks_for(state, goal_id)
    last_depth = str((answered[-1].get("depth") if answered else "") or "basic")
    row = ((state.get("goals") or {}).get(goal_id) or {}) if isinstance(state.get("goals"), dict) else {}
    shown = depth_rank(row.get("depth_shown") or row.get("level_shown"))
    finish = depth_rank(state.get("finish_depth") or row.get("finish_depth")) or 1
    valid_depth = str(valid.get("depth") or "basic")
    intent_now = str(state.get("last_intent") or "")
    if intent_now == "check" and shown >= 1 and shown < finish and depth_rank(valid_depth) <= shown:
        return "layer_already_shown"
    if int(state.get("quiz_left") or 0) > 0 and depth_rank(valid_depth) > shown:
        return ""
    if answered and answered[-1].get("correct") is True and valid_depth == last_depth:
        return "same_layer_after_correct"
    if len(answered) >= 2 and valid_depth == last_depth:
        return "same_layer_after_two_checks"
    return ""


def consider_quick_check(
    raw: object,
    reply: str,
    state: dict,
    spec: dict,
    earlier_texts: list[str],
) -> tuple[dict | None, str, str, str]:
    """Keep, salvage, or drop a present check. Returns kept, reason, question, reply."""
    question = str(raw.get("question") or "").strip() if isinstance(raw, dict) else ""
    kept, reason = inspect_quick_check(raw, reply, state, spec, earlier_texts)
    spoken = reply
    salvage_reason = ""
    if kept is None and reason in {"answer_text_mismatch", "reply_gave_away_answer"} and isinstance(raw, dict):
        salvage_reason = reason
        repaired = dict(raw)
        try:
            options = [str(option).strip() for option in (repaired.get("options") or []) if str(option).strip()]
            correct_index = int(repaired.get("correct_index"))
        except (TypeError, ValueError):
            options = []
            correct_index = -1
        if reason == "answer_text_mismatch" and 0 <= correct_index < len(options):
            repaired["answer_text"] = options[correct_index]
        trial_reply = spoken
        kept_try, reason_try = inspect_quick_check(repaired, trial_reply, state, spec, earlier_texts)
        if kept_try is None and reason_try == "reply_gave_away_answer":
            trial_reply = SAFE_CHECK_REPLY
            kept_try, reason_try = inspect_quick_check(repaired, trial_reply, state, spec, earlier_texts)
        if kept_try is not None:
            kept, reason, spoken = kept_try, salvage_reason, trial_reply
        elif reason_try:
            reason = reason_try
    intent_now = str(state.get("last_intent") or "")
    if kept is not None and intent_now in {"deeper", "move_on", "again", "stuck"}:
        kept, reason = None, f"intent_{intent_now}"
    if kept is not None and (state.get("help_now") or state.get("memory_stuck_now")) and not _explicit_check_request(state):
        kept, reason = None, "stuck_needs_help"
    if kept is not None:
        blocked = _answered_depth_blocks(state, kept)
        if blocked:
            kept, reason = None, blocked
    return kept, reason, question, spoken


def earlier_check_texts(messages: list, checks: dict) -> list[str]:
    earlier = [str(getattr(message, "content", "") or "") for message in messages if getattr(message, "role", "") == "assistant"]
    earlier.extend(str(check.get("question") or "") for check in checks.values() if isinstance(check, dict))
    return earlier


def remember_dropped_check(state: dict, reason: str, question: str, *, recovered: bool) -> None:
    state["last_dropped_check_reason"] = str(reason or "")
    state["last_dropped_check_question"] = str(question or "")
    state["last_dropped_check_recovered"] = "yes" if recovered else "no"


def _goal_for_reply(state: dict, spec: dict | None) -> dict | None:
    if not isinstance(spec, dict):
        return None
    goal_id = str((state.get("last_item_ids") or [""])[0] or "")
    goal = next((item for item in _outcomes(spec) if str(item.get("id") or "") == goal_id), None)
    if goal is None:
        unfinished = unmet_finish_goal(state, spec)
        goal = next((item for item in _outcomes(spec) if unfinished and str(item.get("id") or "") == unfinished["id"]), None)
    return goal if isinstance(goal, dict) else None


def learner_reply_after_drop(reply: str, state: dict, spec: dict | None = None) -> str:
    intent_now = str(state.get("last_intent") or "")
    reason = str(state.get("last_dropped_check_reason") or "")
    goal = _goal_for_reply(state, spec)
    if reason == "stuck_needs_help":
        return "Let us look at that idea another way first. A new quiz can wait."
    if reason in {"layer_already_shown", "same_layer_after_correct", "awaiting_own_words"} and isinstance(spec, dict):
        asked = str(state.get("own_words_asked_for") or "")
        goal_id = str((goal or {}).get("id") or "")
        if asked and asked == goal_id:
            return own_words_needed_line(goal)
        if goal_id:
            state["own_words_asked_for"] = goal_id
        return deeper_ask_line(goal)
    promised = reply_asks_to_choose(reply) or reply_promises_card(reply)
    if promised or intent_now == "check" or int(state.get("quiz_left") or 0) > 0:
        if intent_now in _NO_CARD_INTENTS or reason.startswith("intent_"):
            cleaned = _without_missing_card(reply)
            return cleaned or WALKTHROUGH_NO_CARD
        return check_could_not_open_line(goal) if goal else CHECK_COULD_NOT_OPEN
    return reply


def preview_quick_check(db: Session, session: KcSession, reply: str, raw: object) -> dict:
    if session.recipe != "item_walk":
        raise HTTPException(status_code=422, detail="This session is not a goals lesson.")
    state = _state(session)
    node = db.get(KcNode, session.kc_id)
    spec = session_spec(session, node, persist=False, state=state)
    messages = _messages(db, session)
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    present = isinstance(raw, dict) and bool(raw.get("present"))
    kept, reason, question, spoken = consider_quick_check(raw, reply, state, spec, earlier_check_texts(messages, checks))
    preview_state = dict(state)
    intent_now = str(state.get("last_intent") or "")
    if present and kept is None:
        preview_state["last_dropped_check_reason"] = reason
        rewritten = learner_reply_after_drop(reply, preview_state, spec)
    elif (
        kept is None
        and intent_now in _NO_CARD_INTENTS
        and (reply_promises_card(reply) or reply_asks_to_choose(reply))
    ):
        preview_state["last_dropped_check_reason"] = reason or f"intent_{intent_now}"
        rewritten = learner_reply_after_drop(reply, preview_state, spec)
    else:
        rewritten = spoken if kept is not None else reply
    return {
        "present": present,
        "kept": kept is not None,
        "reason": reason,
        "question": question,
        "reply": rewritten,
        "salvaged": bool(kept is not None and spoken != reply),
    }


def claims_from_tutor(item_decision: object, child_seq: int, reply_seq: int) -> dict:
    raw = item_decision if isinstance(item_decision, dict) else {}
    seen = raw.get("seen") if isinstance(raw.get("seen"), dict) else {}
    goals = []
    for entry in seen.get("goals") or []:
        if not isinstance(entry, dict):
            continue
        checks_met = list(entry.get("checks_met") or []) if isinstance(entry.get("checks_met"), list) else []
        quote = str(entry.get("quote") or "")
        misconception_id = str(entry.get("misconception_id") or "")
        depth = depth_word(entry.get("depth")) or depth_word(entry.get("level"))
        level_raw = entry.get("level")
        level = int(level_raw or 0) if str(level_raw or "").isdigit() or isinstance(level_raw, int) else 0
        if (
            not any(bool(flag) for flag in checks_met)
            and not bool(entry.get("own_words_met"))
            and not quote.strip()
            and not misconception_id.strip()
            and not depth
            and level == 0
        ):
            continue
        goals.append(
            {
                "item_id": str(entry.get("item_id") or ""),
                "checks_met": checks_met,
                "own_words_met": bool(entry.get("own_words_met")),
                "quote": quote,
                "misconception_id": misconception_id,
                "level": level,
                "depth": depth,
            }
        )
    revealed = [str(item) for item in (raw.get("revealed_item_ids") or []) if str(item)]
    skills = []
    for entry in seen.get("skill_signals") or []:
        if isinstance(entry, dict):
            skills.append({"skill": str(entry.get("skill") or ""), "item_id": str(entry.get("item_id") or ""), "seq": child_seq})
    profiles = []
    for entry in seen.get("profile_signals") or []:
        if isinstance(entry, dict):
            profiles.append(
                {
                    "kind": str(entry.get("kind") or ""),
                    "text": str(entry.get("text") or ""),
                    "quote": str(entry.get("quote") or ""),
                    "seq": child_seq,
                }
            )
    return {
        "scored": [
            {
                "seq": child_seq,
                "goals": goals,
                "help_requested": bool(seen.get("help_requested")),
                "question_asked": bool(seen.get("question_asked")),
                "wonder": str(seen.get("wonder") or ""),
                "off_course": bool(seen.get("off_course")),
                "affect": str(seen.get("affect") or "engaged"),
            }
        ],
        "revealed": [{"seq": reply_seq, "item_ids": revealed}] if revealed else [],
        "skill_signals": skills,
        "profile_signals": profiles,
    }


def _insert_evidence(db: Session, session: KcSession, rows: list[dict]) -> None:
    """Write evidence once per unique key. A repeated own-words row is already done."""
    held = {
        (item_id, kind, message_seq)
        for item_id, kind, message_seq in db.execute(
            select(KcEvidence.item_id, KcEvidence.kind, KcEvidence.message_seq).where(
                KcEvidence.session_id == session.id
            )
        )
    }
    for row in rows:
        key = (str(row["item_id"]), str(row["kind"]), int(row["message_seq"]))
        if key in held:
            continue
        held.add(key)
        db.add(
            KcEvidence(
                session_id=session.id,
                student_id=session.student_id,
                kc_id=session.kc_id,
                item_id=row["item_id"],
                kind=row["kind"],
                level=int(row["level"]),
                status=row["status"],
                correct=row.get("correct"),
                with_help=bool(row.get("with_help")),
                decided_by=row.get("decided_by") or "code",
                message_seq=int(row["message_seq"]),
                check_id=row.get("check_id"),
                quote=str(row.get("quote") or ""),
                reason=str(row.get("reason") or ""),
            )
        )
    db.flush()


def _goal_lines(state: dict, spec: dict, changed: list[dict], after_seq: int) -> None:
    texts = {str(item.get("id") or ""): _sentence(item) for item in _outcomes(spec)}
    notes = list(state.get("notes") or [])
    seen = {str(note.get("text") or "") for note in notes if isinstance(note, dict)}
    for change in changed:
        status = change.get("status")
        label = texts.get(str(change.get("id") or ""), "")
        depth = depth_word(change.get("depth_shown") or change.get("level_shown"))
        before_depth = int(change.get("before_depth") or 0)
        pending = []
        if status == "shown":
            pending.append(f"Outcome met: {label}")
        elif status == "shown_with_help":
            pending.append(f"Outcome met with a hint: {label}")
        if depth and depth_rank(depth) > before_depth:
            pending.append(f"Reached {depth_label(depth)}: {label}")
        for text in pending:
            if text in seen:
                continue
            notes.append({"after_seq": after_seq, "text": text})
            seen.add(text)
    state["notes"] = notes


def _code_buttons(state: dict) -> list[dict]:
    buttons = []
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    answered = [(key, check) for key, check in checks.items() if isinstance(check, dict) and check.get("answered_seq")]
    if answered:
        key, check = max(answered, key=lambda item: int(item[1].get("answered_seq") or 0))
        if check.get("correct") is False and not check.get("void") and not check.get("reviewed"):
            buttons.append({"id": "dispute", "label": "I think I'm right", "intent": "dispute", "item_id": ""})
    if state.get("ready_to_close"):
        goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
        if any(isinstance(row, dict) and row.get("status") == "shown_with_help" and row.get("priority") == "core" for row in goals.values()):
            buttons.append({"id": "retry", "label": "Try once more without a hint", "intent": "retry", "item_id": ""})
    return buttons


def complete_opening_buttons(buttons: list[dict], spec: dict, state: dict, reading_level: str) -> list[dict]:
    """Keep the tutor's opening choices, and fill quiz, dig deeper, question, and curiosity."""
    kept = list(buttons)
    fallback = opening_buttons(spec, state, reading_level)
    labels = {str(button.get("label") or "").casefold() for button in kept}
    intents = {str(button.get("intent") or "") for button in kept}
    wonder_count = sum(1 for button in kept if button.get("intent") == "wonder")
    for extra in fallback:
        if len(kept) >= _MAX_BUTTONS:
            break
        intent = str(extra.get("intent") or "")
        label = str(extra.get("label") or "")
        if intent == "wonder":
            if wonder_count >= 2 or label.casefold() in labels:
                continue
            kept.append({**extra, "id": f"b{len(kept) + 1}"})
            labels.add(label.casefold())
            wonder_count += 1
            intents.add(intent)
            continue
        if intent not in intents:
            kept.append({**extra, "id": f"b{len(kept) + 1}"})
            intents.add(intent)
            labels.add(label.casefold())
    if "check" not in intents or "deeper" not in intents or wonder_count < 1:
        return fallback
    return kept[:_MAX_BUTTONS]


def dismiss_open_check(state: dict) -> None:
    open_id = state.get("open_check_id")
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    check = checks.get(open_id) if open_id else None
    if isinstance(check, dict) and not check.get("answered_seq"):
        check["dismissed"] = True
    state["open_check_id"] = None


_DEPTH_PRAISE = re.compile(
    r"[^.!?]*(?:went deeper|deeper layer|deeper picture|deeper move|that's the deeper|that is the deeper)[^.!?]*[.!?]?",
    re.I,
)


def honest_depth_reply(reply: str, changed: list[dict]) -> str:
    rose = any(depth_rank(change.get("depth_shown") or change.get("level_shown")) > int(change.get("before_depth") or 0) for change in changed)
    if rose:
        return reply
    cleaned = _DEPTH_PRAISE.sub("", str(reply or "")).strip()
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned or str(reply or "")


def is_non_answer_quiz(text: object) -> bool:
    folded = str(text or "").strip().casefold()
    return folded.startswith(("quiz me", "test me"))


def stuck_nudge_question_safe(unfinished: dict) -> str:
    from app.item_cues import stuck_nudge_question

    return stuck_nudge_question(unfinished)


def rewrite_child_cue_reply(
    reply: str,
    child_text: str,
    messages: list,
    state: dict,
    spec: dict,
    changed: list[dict],
) -> str:
    prior_tutor = ""
    for message in reversed(messages or []):
        role = message.get("role") if isinstance(message, dict) else getattr(message, "role", "")
        content = message.get("content") if isinstance(message, dict) else getattr(message, "content", "")
        if role == "assistant" and str(content or "").strip():
            prior_tutor = str(content)
            break
    if is_start_over(child_text):
        return reply
    if is_bare_yes(child_text) and tutor_asked_question(prior_tutor):
        folded = _norm(reply)
        if any(token in folded for token in ("let's begin", "lets begin", "today we learn", "today's topic", "here's what success")):
            question = shorter_question(prior_tutor)
            return f"Please answer in a sentence. {question}"
        if "?" not in reply:
            return f"Tell me in a sentence. {shorter_question(prior_tutor)}"
        return reply
    if is_stuck_nudge(child_text):
        unfinished = unmet_finish_goal(state, spec)
        if unfinished is None:
            return reply
        state["stuck_question_asked"] = stuck_nudge_reply(unfinished)
        return stuck_nudge_reply(unfinished)
    if str(state.get("last_intent") or "") == "check" and is_non_answer_quiz(child_text):
        goal = _goal_for_reply(state, spec)
        asked = str(state.get("own_words_asked_for") or "")
        goal_id = str((goal or {}).get("id") or "")
        shown = 0
        if goal_id:
            row = ((state.get("goals") or {}).get(goal_id) or {}) if isinstance(state.get("goals"), dict) else {}
            shown = depth_rank(row.get("depth_shown") or row.get("level_shown"))
        finish = depth_rank(state.get("finish_depth")) or 1
        if shown >= 1 and shown < finish:
            prior = prior_tutor.casefold()
            already_asked = bool(asked and asked == goal_id and ("own words" in prior or "sentence" in prior))
            if already_asked:
                return own_words_needed_line(goal)
            if goal_id:
                state["own_words_asked_for"] = goal_id
            if "own words" not in reply.casefold():
                return deeper_ask_line(goal)
    recorded_checks = [entry for entry in (state.get("last_recorded") or []) if isinstance(entry, dict) and entry.get("what") == "check" and entry.get("result") == "counted"]
    finish = depth_rank(state.get("finish_depth")) or 1
    if recorded_checks and finish >= 2:
        unfinished = unmet_finish_goal(state, spec)
        if unfinished is not None and "sentence" not in reply.casefold() and "own words" not in reply.casefold():
            return f"{reply.rstrip()} Say that idea in one sentence. {stuck_nudge_question_safe(unfinished)}"
    recorded = [entry for entry in (state.get("last_recorded") or []) if isinstance(entry, dict)]
    missed = next((entry for entry in recorded if entry.get("what") == "own_words" and entry.get("result") == "rejected"), None)
    if missed and "?" not in reply:
        goal = next((item for item in _outcomes(spec) if str(item.get("id") or "") == str(missed.get("item_id") or "")), None)
        piece = missing_piece_line(goal, child_text)
        return f"{reply.rstrip()} One piece is still missing: {piece} Can you add that in a sentence?"
    return reply


def depth_change_sentence(changed: list[dict], spec: dict) -> str:
    texts = {str(item.get("id") or ""): _sentence(item) for item in _outcomes(spec)}
    lines: list[str] = []
    for change in changed:
        depth = depth_word(change.get("depth_shown") or change.get("level_shown"))
        before = int(change.get("before_depth") or 0)
        if not depth or depth_rank(depth) <= before:
            continue
        label = texts.get(str(change.get("id") or ""), "this outcome").rstrip(".!?")
        if depth == "basic":
            lines.append(f"You made a start on {label}.")
        elif depth == "deeper":
            lines.append(f"You went deeper on {label}.")
        else:
            lines.append(f"You showed a careful expert understanding of {label}.")
    return " ".join(lines)


def opening_buttons(spec: dict, state: dict, reading_level: str) -> list[dict]:
    """Fallback opening choices when the tutor returns none."""
    outcomes = _outcomes(spec)
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    unmet = []
    for item in outcomes:
        goal_id = str(item.get("id") or "")
        row = goals.get(goal_id) if isinstance(goals.get(goal_id), dict) else {}
        status = str(row.get("status") or "not_yet")
        if goal_id and status not in {"shown", "shown_with_help"}:
            unmet.append(item)
    first = unmet[0] if unmet else (outcomes[0] if outcomes else None)
    suggestions: list[dict] = []
    if first is not None:
        goal_id = str(first.get("id") or "")
        suggestions.append({"label": "Quiz me on this", "intent": "check", "item_id": goal_id})
        suggestions.append({"label": "I want to dig deeper", "intent": "deeper", "item_id": goal_id})
    suggestions.append({"label": "I have a question", "intent": "wonder", "item_id": ""})
    suggestions.append({"label": "I'm curious", "intent": "wonder", "item_id": ""})
    return validate_buttons(suggestions, state, spec, reading_level)


def next_step_buttons(spec: dict, state: dict, reading_level: str) -> list[dict]:
    """One next step when a deeper turn left the child with no reply buttons."""
    fallback = opening_buttons(spec, state, reading_level)
    teaching = [button for button in fallback if button.get("intent") in {"check", "deeper", "again", "wonder"}]
    return teaching[:1]


def wonder_offer_buttons(*, explore: bool) -> list[dict]:
    buttons = []
    if explore:
        buttons.append({"id": "explore-wonder", "label": "Explore it now", "intent": "explore_wonder", "item_id": ""})
    buttons.append({"id": "save-wonder", "label": "Save it to my Wonder Jar", "intent": "save_wonder", "item_id": ""})
    buttons.append({"id": "back-lesson", "label": "Back to the lesson", "intent": "continue", "item_id": ""})
    return buttons


def item_turn(db: Session, session: KcSession, body: dict) -> dict:
    from app.kc import _add_message, session_out
    from app.item_reply import reply_is_unreadable
    from app.turn_receipt import claim_answer

    del reply_is_unreadable
    from app.item_wonder import is_placeholder_question, is_real_child_question

    answer = str(body.get("answer") or "").strip()
    if not answer:
        raise HTTPException(status_code=422, detail="Write an answer first.")
    intent_hint = str(body.get("intent") or "")
    if intent_hint == "explain":
        intent_hint = "again"
    if is_placeholder_question(answer) and intent_hint in {"", "wonder"}:
        raise HTTPException(status_code=422, detail="Write your question first.")
    turn_id = str(body.get("turn_id") or "").strip()
    claimed = None
    if turn_id:
        claimed = claim_answer(
            db,
            session,
            turn_id=turn_id,
            revision=body.get("revision"),
            answer=answer,
            legacy_payload=lambda receipt: answer,
        )
        if claimed["replayed"]:
            return {**claimed["result"], "replayed": True}
    elif session.status == "completed":
        raise HTTPException(status_code=422, detail="This component session is already finished.")
    if session.status == "completed":
        raise HTTPException(status_code=422, detail="This component session is already finished.")
    prior = _messages(db, session)
    last = prior[-1] if prior else None
    # A failed model call can release the claim after this line was stored.
    # Sending the same unanswered line again must not write it twice.
    if last is not None and last.role == "user" and str(last.content or "").strip() == answer:
        stored = last
    else:
        stored = _add_message(db, session, "user", answer)
    state = _state(session)
    if stored is not last:
        state["child_turns"] = int(state.get("child_turns") or 0) + 1
    state["last_recorded"] = []
    state["last_child_text"] = answer
    intent = str(body.get("intent") or "")
    if intent == "explain":
        intent = "again"
    if intent not in _INTENTS:
        intent = ""
    requested = depth_word(body.get("depth"))
    if not requested:
        requested = _requested_depth_from_text(answer)
    if requested and not intent:
        intent = "check" if _CHECK_LEVEL.search(answer) else "deeper"
    spec_now = session_spec(session, db.get(KcNode, session.kc_id), persist=False, state=state)
    if intent == "check" and not requested:
        named = str(body.get("item_id") or "") or str((state.get("last_item_ids") or [""])[0] or "")
        goals_now = state.get("goals") if isinstance(state.get("goals"), dict) else {}
        row_now = goals_now.get(named) if named and isinstance(goals_now.get(named), dict) else None
        if row_now is None:
            finish_rank = depth_rank(finish_depth_of(spec_now))
            for goal_id, held in goals_now.items():
                if isinstance(held, dict) and str(held.get("priority") or "core") != "stretch":
                    if depth_rank(held.get("depth_shown") or held.get("level_shown")) < finish_rank:
                        named = str(goal_id)
                        row_now = held
                        break
        shown_now = depth_rank((row_now or {}).get("depth_shown") or (row_now or {}).get("level_shown"))
        finish_rank = depth_rank(finish_depth_of(spec_now))
        if shown_now >= 1 and shown_now < finish_rank:
            requested = depth_word(shown_now + 1) or "deeper"
            if named:
                state["last_item_ids"] = [named]
            state["awaiting_own_words"] = named or True
    state["last_intent"] = intent
    state["last_requested_depth"] = requested
    named_item = str(body.get("item_id") or "")
    if named_item:
        state["last_item_ids"] = [named_item]
    node = db.get(KcNode, session.kc_id)
    spec = session_spec(session, node, persist=True, state=state)
    goal_for_maps = db.get(KcGoal, session.goal_id)
    session_maps(session, goal_for_maps, spec, persist=True, state=state)
    check_id = str(body.get("check_id") or "")
    choice_index = body.get("choice_index")
    answering_check = bool(check_id and check_id == state.get("open_check_id") and isinstance(choice_index, int))
    quiz_count = quiz_request_count(answer, intent)
    if quiz_count:
        state["quiz_left"] = quiz_count
    elif answering_check and int(state.get("quiz_left") or 0) > 0:
        state["last_intent"] = "check"
    elif not answering_check:
        state["quiz_left"] = 0
    if answering_check:
        marked = mark_check(state, check_id, choice_index, str(body.get("sureness") or ""), stored.seq)
        _insert_evidence(db, session, marked["rows"])
        check = (state.get("checks") or {}).get(check_id) or {}
        for goal_id in check.get("item_ids") or []:
            state["last_recorded"].append(
                {
                    "item_id": goal_id,
                    "what": "check",
                    "result": "counted" if marked["correct"] else "rejected",
                    "reason": "" if marked["correct"] else "wrong_answer",
                }
            )
        changed = recompute(state)
        _goal_lines(state, spec, changed, stored.seq)
        state["pending_depth_changes"] = changed
    elif state.get("open_check_id") and intent != "stuck":
        dismiss_open_check(state)
    if intent == "stuck":
        named = str(body.get("item_id") or "")
        if state.get("open_check_id"):
            open_row = (state.get("checks") or {}).get(state.get("open_check_id")) or {}
            targets = [str(goal_id) for goal_id in (open_row.get("item_ids") or [])]
        else:
            targets = [named] if named else list(state.get("last_item_ids") or [])
        for goal_id in targets:
            set_latch(state, goal_id)
    if intent == "save_wonder":
        from app.item_wonder import save_wonder

        offered = state.get("offered_wonder") if isinstance(state.get("offered_wonder"), dict) else {}
        student = db.get(Student, session.student_id)
        goal = db.get(KcGoal, session.goal_id)
        offered_text = str(offered.get("text") or "")
        if student is not None and goal is not None and is_real_child_question(offered_text):
            save_wonder(db, student, goal, text=offered_text, source="child", node=node, session=session)
        state["offered_wonder"] = None
    if intent == "explore_wonder":
        from app.item_wonder import save_wonder, set_status

        offered = state.get("offered_wonder") if isinstance(state.get("offered_wonder"), dict) else {}
        student = db.get(Student, session.student_id)
        goal = db.get(KcGoal, session.goal_id)
        offered_text = str(offered.get("text") or "")
        if student is not None and goal is not None and is_real_child_question(offered_text):
            saved = save_wonder(db, student, goal, text=offered_text, source="child", node=node, session=session)
            if saved is not None:
                set_status(db, uuid.UUID(saved["id"]), "explored")
        state["last_intent"] = "explore_wonder"
        state["offered_wonder"] = None
        state["wonder_turns_used"] = int(state.get("wonder_turns_used") or 0) + 1
    if intent == "dispute":
        state["disputes"] = int(state.get("disputes") or 0) + 1
        state["disputed_check_id"] = _disputable(state)
    from app.item_memory import notice_lesson

    notice_lesson(db, session, spec=spec, state=state, phase="turn")
    _save(session, state)
    payload = item_session_out(db, session)
    payload.update(item_prompt_for(db, session, answer))
    payload["reply"] = ""
    payload["passed"] = False
    payload["unit_complete"] = False
    payload["course_complete"] = False
    del session_out
    return payload


def _disputable(state: dict) -> str | None:
    checks = state.get("checks") if isinstance(state.get("checks"), dict) else {}
    answered = [(key, check) for key, check in checks.items() if isinstance(check, dict) and check.get("answered_seq")]
    if not answered:
        return None
    key, check = max(answered, key=lambda item: int(item[1].get("answered_seq") or 0))
    if check.get("correct") is not False or check.get("void") or check.get("reviewed"):
        return None
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    if any(isinstance(goals.get(goal_id), dict) and goals[goal_id].get("dispute_void_used") for goal_id in check.get("item_ids") or []):
        return None
    return key


def apply_item_decision(db: Session, session: KcSession, body: dict) -> dict:
    from app.kc import _add_message
    from app.item_reply import SAY_THAT_AGAIN, reply_is_unreadable
    from app.turn_receipt import prepare_answer_commit, seal_receipt

    turn_id = str(body.get("turn_id") or "").strip()
    receipt = None
    pending_answer = ""
    if turn_id:
        prepared = prepare_answer_commit(db, session, turn_id)
        if prepared.get("replay"):
            return {**prepared["replay"], "replayed": True}
        receipt = prepared.get("receipt")
        pending_answer = str(prepared.get("pending") or "")
    if session.status == "completed":
        raise HTTPException(status_code=422, detail="This component session is already finished.")
    reply = str(body.get("reply") or "").strip()
    blank = bool(body.get("reply_unreadable")) or reply_is_unreadable(reply)
    if blank:
        reply = SAY_THAT_AGAIN
    elif not reply:
        raise HTTPException(status_code=422, detail="The tutor did not write a reply.")
    try:
        safety_flag = normalize_safety_flag(body.get("safety_flag", "none"))
    except AiSafetyError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    state = _state(session)
    node = db.get(KcNode, session.kc_id)
    spec = session_spec(session, node, persist=True, state=state)
    messages = _messages(db, session)
    child = None
    if pending_answer:
        child = next(
            (
                message
                for message in reversed(messages)
                if message.role == "user" and str(message.content or "").strip() == pending_answer.strip()
            ),
            None,
        )
    if child is None:
        child = next((message for message in reversed(messages) if message.role == "user"), None)
    if blank:
        stored = _add_message(db, session, "assistant", reply)
        state["disputed_check_id"] = None
        state["buttons"] = []
        _save(session, state)
        result = item_session_out(db, session)
        result.update({"reply": reply, "passed": False, "unit_complete": False, "course_complete": False})
        return seal_receipt(db, session, receipt, result)
    if safety_flag != "none":
        stored = _add_message(db, session, "assistant", reply)
        record_safety_event(
            db,
            student_id=session.student_id,
            kc_session_id=session.id,
            kc_message_id=stored.id,
            course_id=session.goal_id,
            node_id=session.kc_id,
            tutor_profile_id=session.tutor_profile_id,
            category=safety_flag,
            child_message="" if child is None else child.content,
            tutor_reply=reply,
        )
        result = item_session_out(db, session)
        result.update(
            {
                "reply": reply,
                "passed": False,
                "unit_complete": False,
                "course_complete": False,
                "safety_flag": safety_flag,
            }
        )
        return seal_receipt(db, session, receipt, result)

    decision = body.get("item_decision") if isinstance(body.get("item_decision"), dict) else {}
    disputed = state.get("disputed_check_id")
    if disputed:
        checks = state.setdefault("checks", {})
        check = checks.get(disputed)
        if isinstance(check, dict):
            check["reviewed"] = True
            review = decision.get("check_review") if isinstance(decision.get("check_review"), dict) else {}
            if review.get("reviewed") is True and review.get("key_stands") is False:
                void_check(state, disputed, "key_in_doubt")
                for goal_id in check.get("item_ids") or []:
                    state.setdefault("last_recorded", []).append(
                        {"item_id": goal_id, "what": "check", "result": "void", "reason": "key_in_doubt"}
                    )
                rows = list(
                    db.scalars(
                        select(KcEvidence).where(KcEvidence.session_id == session.id, KcEvidence.check_id == disputed)
                    )
                )
                for row in rows:
                    row.status = "void"
                    row.reason = "key_in_doubt"
        state["disputed_check_id"] = None

    reply_seq = (messages[-1].seq if messages else 0) + 1
    child_seq = child.seq if child is not None else 0
    claims = claims_from_tutor(decision, child_seq, reply_seq)
    student = db.get(Student, session.student_id)
    style = effective_child_profile(student).get("expression_style") or "short_phrases"
    applied = apply_claims(
        state,
        spec,
        claims,
        messages=_message_dicts(messages),
        expression_style=style,
        source="tutor",
    )
    _insert_evidence(db, session, applied["rows"])
    state.setdefault("last_recorded", []).extend(applied["recorded"])
    nudge = None
    for entry in applied["recorded"]:
        if not isinstance(entry, dict):
            continue
        if entry.get("result") == "rejected" and entry.get("reason") == "too_short":
            nudge = {
                "item_id": str(entry.get("item_id") or ""),
                "kind": "too_short",
                "target_depth": depth_word(entry.get("asked_depth")) or "basic",
            }
            break
        if entry.get("result") == "counted" and entry.get("capped") is True:
            nudge = {
                "item_id": str(entry.get("item_id") or ""),
                "kind": "capped",
                "shown_depth": depth_word(entry.get("depth")) or "basic",
                "target_depth": depth_word(entry.get("asked_depth")) or "deeper",
            }
            break
    state["almost_there_nudge"] = nudge
    seen = decision.get("seen") if isinstance(decision.get("seen"), dict) else {}
    state["help_requested_now"] = bool(seen.get("help_requested"))
    state["revealed_now"] = [str(item) for item in (decision.get("revealed_item_ids") or []) if str(item)]
    move = str(decision.get("move") or "")
    goal_ids = {str(item.get("id") or "") for item in _outcomes(spec) if item.get("id")}
    item_ids = [str(item) for item in (decision.get("item_ids") or []) if str(item) in goal_ids]
    state["last_move"] = move
    state["last_item_ids"] = item_ids
    if move in {"explanation", "worked_example"}:
        for goal_id in item_ids:
            row = (state.get("goals") or {}).get(goal_id)
            if isinstance(row, dict):
                row["taught"] = True

    open_id = state.get("open_check_id")
    checks = state.setdefault("checks", {})
    attached_answer = ""
    if open_id and isinstance(checks.get(open_id), dict):
        check = checks[open_id]
        options = check.get("options") if isinstance(check.get("options"), list) else []
        key = int(check.get("key_index") or 0)
        if 0 <= key < len(options) and _contains(reply, str(options[key])):
            for goal_id in check.get("item_ids") or []:
                set_latch(state, str(goal_id))
        if 0 <= key < len(options):
            attached_answer = str(options[key])
    else:
        earlier = earlier_check_texts(messages, checks)
        raw_check = decision.get("quick_check")
        valid, drop_reason, rejected_question, salvaged_reply = consider_quick_check(raw_check, reply, state, spec, earlier)
        present = isinstance(raw_check, dict) and bool(raw_check.get("present"))
        prior_reason = str(body.get("prior_dropped_check_reason") or "").strip()
        prior_question = str(body.get("prior_dropped_check_question") or "").strip()
        if present and valid is None:
            state["dropped_checks"] = int(state.get("dropped_checks") or 0) + 1
            remember_dropped_check(state, drop_reason or prior_reason, rejected_question or prior_question, recovered=False)
            reply = learner_reply_after_drop(reply, state, spec)
        elif valid is not None:
            if salvaged_reply != reply:
                reply = salvaged_reply
            if drop_reason:
                remember_dropped_check(state, drop_reason, rejected_question, recovered=True)
            elif prior_reason:
                remember_dropped_check(state, prior_reason, prior_question or rejected_question, recovered=True)
            number = len(checks) + 1
            check_id = f"chk_{number}"
            order = list(range(len(valid["options"])))
            random.Random(f"{session.id}:{number}").shuffle(order)
            shuffled = [valid["options"][index] for index in order]
            key_index = order.index(valid["correct_index"])
            checks[check_id] = {
                "item_ids": valid["item_ids"],
                "purpose": valid["purpose"],
                "depth": valid.get("depth") or "basic",
                "source": "tutor",
                "question": valid["question"],
                "options": shuffled,
                "key_index": key_index,
                "why": valid["why"],
                "asked_seq": reply_seq,
                "answered_seq": None,
                "picked_index": None,
                "correct": None,
                "sureness": "",
                "reviewed": False,
                "void": False,
                "void_reason": "",
            }
            state["open_check_id"] = check_id
            left = int(state.get("quiz_left") or 0)
            if left > 0:
                state["quiz_left"] = left - 1
            attached_answer = str(valid.get("answer_text") or "")
        if (
            not state.get("open_check_id")
            and str(state.get("last_intent") or "") in _NO_CARD_INTENTS
            and (reply_promises_card(reply) or reply_asks_to_choose(reply))
        ):
            if not present:
                remember_dropped_check(state, f"intent_{state.get('last_intent')}", "", recovered=False)
            reply = learner_reply_after_drop(reply, state, spec)

    reading = effective_child_profile(student).get("reading_level") or ""
    buttons = validate_buttons(decision.get("suggestions"), state, spec, reading)
    buttons.extend(_code_buttons(state))
    from app.item_wonder import is_real_child_question, looks_like_child_question

    wonder = str(((decision.get("seen") or {}) if isinstance(decision.get("seen"), dict) else {}).get("wonder") or "").strip()
    child_text = "" if child is None else child.content
    last_intent = str(state.get("last_intent") or "")
    asked_placeholder = last_intent == "wonder" and not is_real_child_question(child_text)
    tutor_wonder = (
        wonder
        and is_real_child_question(wonder)
        and is_real_child_question(child_text)
        and wonder.casefold() in child_text.casefold()
        and not asked_placeholder
    )
    folded_child = child_text.casefold()
    child_wonder = (
        looks_like_child_question(child_text)
        and not asked_placeholder
        and not state.get("open_check_id")
        and ("?" in child_text or folded_child.startswith("i wonder") or last_intent == "wonder")
    )
    if tutor_wonder or child_wonder:
        if not tutor_wonder:
            wonder = child_text
        state["offered_wonder"] = {"text": wonder}
        goal_row = db.get(KcGoal, session.goal_id)
        budget = int(done_rule_of(goal_row).get("wonder_turns") or 2) if goal_row is not None else 2
        explore = int(state.get("wonder_turns_used") or 0) < budget
        kept = [button for button in buttons if button.get("intent") in {"dispute", "retry"}]
        buttons = wonder_offer_buttons(explore=explore) + kept
    else:
        state["offered_wonder"] = None
    teaching = [button for button in buttons if button.get("intent") not in {"dispute", "retry"}]
    if str(state.get("last_intent") or "") == "deeper" and not teaching:
        buttons = next_step_buttons(spec, state, reading) + [button for button in buttons if button.get("intent") in {"dispute", "retry"}]
    state["buttons"] = buttons
    attached = bool(state.get("open_check_id")) and not open_id
    if move in {"explanation", "worked_example", "chat"} and not attached:
        state["explain_streak"] = int(state.get("explain_streak") or 0) + 1
    else:
        state["explain_streak"] = 0
    changed = list(state.pop("pending_depth_changes", None) or [])
    seen_ids = {str(change.get("id") or "") for change in changed}
    for change in applied.get("changes") or []:
        goal_id = str(change.get("id") or "")
        if goal_id in seen_ids:
            held = next(item for item in changed if str(item.get("id") or "") == goal_id)
            if depth_rank(change.get("depth_shown") or change.get("level_shown")) > depth_rank(held.get("depth_shown") or held.get("level_shown")):
                held.update(change)
            continue
        changed.append(change)
        seen_ids.add(goal_id)
    for change in recompute(state):
        if str(change.get("id") or "") not in seen_ids:
            changed.append(change)
    state["last_depth_changes"] = changed
    if state.get("ready_to_close"):
        state["ready_to_close_offered"] = True
    spoken = depth_change_sentence(changed, spec)
    if spoken and spoken.casefold() not in reply.casefold():
        reply = f"{reply} {spoken}".strip()
    reply = honest_depth_reply(reply, changed)
    if any(isinstance(entry, dict) and entry.get("what") == "own_words" and entry.get("result") == "counted" for entry in (state.get("last_recorded") or [])):
        state.pop("awaiting_own_words", None)
        state.pop("own_words_asked_for", None)
    reply = rewrite_child_cue_reply(reply, child_text, messages, state, spec, changed)
    if last_intent in {"example", "again"} or move in {"worked_example", "explanation"}:
        state["last_example"] = reply[:240]
    diagram = kept_lesson_diagram(
        decision.get("diagram"),
        intent=str(state.get("last_intent") or ""),
        move=move,
        open_check_id=state.get("open_check_id"),
        attaching_check=bool(state.get("open_check_id")) and not open_id,
        answer=attached_answer,
        frozen_maps=state.get("maps"),
    )
    stored = _add_message(db, session, "assistant", reply, diagram=diagram)
    _goal_lines(state, spec, changed, stored.seq)
    if child is not None:
        state["scored_through_seq"] = child.seq
    from app.item_memory import notice_lesson

    notice_lesson(db, session, spec=spec, state=state, phase="decision")
    _save(session, state)
    result = item_session_out(db, session)
    result.update({"reply": reply, "passed": False, "unit_complete": False, "course_complete": False, "safety_flag": safety_flag})
    return seal_receipt(db, session, receipt, result)


def record_item_opening(db: Session, session: KcSession, content: str, item_decision: object, safety_flag: str) -> dict:
    from app.kc import _add_message
    from app.item_reply import SAY_THAT_AGAIN, reply_is_unreadable

    messages = _messages(db, session)
    if any(message.role == "assistant" for message in messages):
        return item_session_out(db, session)
    reply = str(content or "").strip()
    if reply_is_unreadable(reply) or not reply:
        reply = SAY_THAT_AGAIN
    try:
        flag = normalize_safety_flag(safety_flag)
    except AiSafetyError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    decision = item_decision if isinstance(item_decision, dict) else {}
    diagram = None if flag != "none" or reply == SAY_THAT_AGAIN else kept_lesson_diagram(
        decision.get("diagram"),
        frozen_maps=(session.item_state or {}).get("maps") if isinstance(session.item_state, dict) else None,
    )
    stored = _add_message(db, session, "assistant", reply, diagram=diagram)
    if flag != "none":
        record_safety_event(
            db,
            student_id=session.student_id,
            kc_session_id=session.id,
            kc_message_id=stored.id,
            course_id=session.goal_id,
            node_id=session.kc_id,
            tutor_profile_id=session.tutor_profile_id,
            category=flag,
            child_message="",
            tutor_reply=reply,
        )
    state = _state(session)
    node = db.get(KcNode, session.kc_id)
    spec = session_spec(session, node, persist=True, state=state)
    student = db.get(Student, session.student_id)
    reading = effective_child_profile(student).get("reading_level") or ""
    buttons = validate_buttons(
        decision.get("suggestions"),
        state,
        spec,
        reading,
    )
    buttons = complete_opening_buttons(buttons, spec, state, reading)
    state["buttons"] = buttons
    _save(session, state)
    result = item_session_out(db, session)
    result["safety_flag"] = flag
    return result


def finish_item_session(db: Session, session: KcSession, revision: int | None) -> dict:
    from app.kc import _mark_fragile, _mark_known, _node_or_404, _others_known, _stamp_run_finished, _student_or_404
    from app.turn_receipt import _check_revision, _lock

    _lock(db, session)
    _check_revision(session, revision)
    if session.status == "completed":
        raise HTTPException(status_code=422, detail="This component session is already finished.")
    state = _state(session)
    recompute(state)
    if not state.get("ready_to_close"):
        raise HTTPException(status_code=422, detail="There are goals still open.")
    dismiss_open_check(state)
    node = _node_or_404(db, session.kc_id)
    student = _student_or_404(db, session.student_id)
    goal = db.get(KcGoal, session.goal_id)
    chosen = verdict(state) or "fragile"
    session.verdict = chosen
    session.status = "completed"
    if chosen == "known":
        _mark_known(db, session, node)
    else:
        _mark_fragile(db, session, node)
    spec = session_spec(session, node, persist=True, state=state)
    goals_result = {}
    for item in _outcomes(spec):
        if item.get("priority") == "stretch":
            continue
        goal_id = str(item.get("id") or "")
        row = (state.get("goals") or {}).get(goal_id) or {}
        helped = str(row.get("status") or "") == "shown_with_help"
        goals_result[goal_id] = {
            "level_shown": int(row.get("level_shown") or 0),
            "with_help": helped,
            "child_view": str(row.get("child_view") or ""),
        }
    session.block_results = []
    flag_modified(session, "block_results")
    from app.kc import _get_state

    stored = _get_state(db, session.student_id, node.id)
    stored.result = {
        "status": chosen,
        "verdict": chosen,
        "rubric_met": [],
        "justification": "Known." if chosen == "known" else "Finished with help.",
        "strong": "Known." if chosen == "known" else "Finished with help.",
        "work_on": "",
        "reply": "Known." if chosen == "known" else "Finished with help.",
        "requirements": [],
        "goals": goals_result,
    }
    from app.graph2 import apply_sync_close
    from app.item_memory import close_lesson_memory, promote_notes
    from app.parent_copilot import record_parent_session_digest

    messages = [
        {"role": message.role, "content": message.content, "seq": message.seq, "step": message.step}
        for message in _messages(db, session)
    ]
    close_sync = apply_sync_close(
        db,
        session=session,
        student=student,
        goal=goal,
        node=node,
        blocks=[],
        messages=messages,
    )
    record_parent_session_digest(db, session=session, student=student, goal=goal, node=node)
    close_lesson_memory(db, session)
    if goal is not None:
        promote_notes(db, student, goal)
        from app.item_memory import prune_long_term, long_term_items, save_long_term
        from app.models import StudentEducationalState

        edu = db.get(StudentEducationalState, student.id)
        if edu is not None:
            save_long_term(edu, prune_long_term(long_term_items(edu)))
    course_complete = bool(goal is not None and _others_known(db, student, goal, node))
    if course_complete and goal is not None:
        _stamp_run_finished(db, session)
    session.revision = int(session.revision or 0) + 1
    _save(session, state)
    db.flush()
    payload = item_session_out(db, session)
    payload["graph2_judge_pending"] = bool(close_sync.get("judge_pending"))
    payload["course_complete"] = course_complete
    payload["unit_complete"] = True
    return payload


def item_variables(db: Session, session: KcSession) -> list[dict[str, str]]:
    from app.kc import _course_or_404, _node_or_404, _row, _student_or_404
    from app.item_memory import debug_memory_rows

    goal = _course_or_404(db, session.goal_id)
    node = _node_or_404(db, session.kc_id)
    student = _student_or_404(db, session.student_id)
    state = _state(session)
    rows = [
        _row("steering_mode", session.steering_mode or goal.steering_mode, "L2 · This turn"),
        _row("lesson_format", goal.lesson_format, "L1 · What to teach"),
        _row("scored_through_seq", state.get("scored_through_seq"), "L2 · This turn"),
        _row("last_recorded", state.get("last_recorded"), "L6 · What just happened"),
        _row("claims_made", state.get("claims_made"), "L2 · This turn"),
        _row("claims_rejected", state.get("claims_rejected"), "L2 · This turn"),
        _row("lenient_suspect", state.get("lenient_suspect"), "L2 · This turn"),
        _row("dropped_checks", state.get("dropped_checks"), "L2 · This turn"),
        _row("last_dropped_check_reason", state.get("last_dropped_check_reason"), "L2 · This turn"),
        _row("last_dropped_check_question", state.get("last_dropped_check_question"), "L2 · This turn"),
        _row("last_dropped_check_recovered", state.get("last_dropped_check_recovered"), "L2 · This turn"),
        _row("voided_checks", state.get("voided_checks"), "L2 · This turn"),
        _row("disputes", state.get("disputes"), "L2 · This turn"),
    ]
    for goal_id, row in (state.get("goals") or {}).items():
        if isinstance(row, dict):
            rows.append(_row(f"goal {goal_id}", f"{row.get('status')} depth {depth_word(row.get('depth_shown') or row.get('level_shown')) or 'none'} {row.get('evidence')}", "L1 · What to teach"))
    for check_id, check in (state.get("checks") or {}).items():
        if isinstance(check, dict):
            rows.append(
                _row(
                    f"check {check_id}",
                    f"{check.get('question')} key {check.get('key_index')} {check.get('why')} pick {check.get('picked_index')} void {check.get('void')}",
                    "L6 · What just happened",
                )
            )
    rows.extend(debug_memory_rows(db, student, goal, node, session, state))
    return rows


def goals_course_counts(session: KcSession | None, node: KcNode) -> tuple[int, int, int, int]:
    spec = session_spec(session, node) if session is not None else _node_spec(node)
    core = [item for item in _outcomes(spec) if item.get("priority") != "stretch"]
    total = len(core)
    if session is None:
        return 0, total, 0, 0
    state = session.item_state if isinstance(session.item_state, dict) else {}
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    shown = 0
    helped = 0
    done = 0
    for item in core:
        row = goals.get(str(item.get("id") or "")) or {}
        status = str(row.get("status") or "")
        if status in {"shown", "shown_with_help"}:
            done += 1
        if status == "shown":
            shown += 1
        if status == "shown_with_help":
            helped += 1
    return done, total, shown, helped


def goals_depth_progress(session: KcSession | None, node: KcNode) -> dict:
    """Outcome-depth counts for path stars, rings, and parent progress."""
    spec = session_spec(session, node) if session is not None else _node_spec(node)
    core = [item for item in _outcomes(spec) if item.get("priority") != "stretch"]
    finish = finish_depth_of(spec)
    finish_rank = depth_rank(finish) or 1
    total = len(core)
    empty = {
        "shown_outcomes": 0,
        "total_outcomes": total,
        "first_try_outcomes": 0,
        "helped_outcomes": 0,
        "depth_rungs": 0,
        "depth_rungs_total": total * finish_rank,
        "finish_depth": finish,
    }
    if session is None:
        return empty
    state = session.item_state if isinstance(session.item_state, dict) else {}
    goals = state.get("goals") if isinstance(state.get("goals"), dict) else {}
    shown = 0
    helped = 0
    done = 0
    depth_rungs = 0
    for item in core:
        row = goals.get(str(item.get("id") or "")) or {}
        status = str(row.get("status") or "")
        rank = depth_rank(row.get("depth_shown") or row.get("level_shown"))
        depth_rungs += rank
        if status in {"shown", "shown_with_help"} or rank >= finish_rank:
            done += 1
        if status == "shown" or (rank >= finish_rank and status != "shown_with_help" and not row.get("depth_help")):
            shown += 1
        if status == "shown_with_help" or row.get("depth_help"):
            helped += 1
    return {
        "shown_outcomes": done,
        "total_outcomes": total,
        "first_try_outcomes": shown,
        "helped_outcomes": helped,
        "depth_rungs": depth_rungs,
        "depth_rungs_total": total * finish_rank,
        "finish_depth": finish,
    }
