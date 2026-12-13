"""Deterministic speech policy, 5 seed-pinned Qwen voice presets, spoiler-safe ASR hints & Tier-2 TTS cache.

Standing invariants:
- NEVER imports `blind_evaluator`, `kc_prompt`, or `kc_loop` (epistemic spoiler quarantine).
- Zero child audio bytes ever pass through or persist in this module.
- `tts_audio_cache` stores ONLY child-PII-free shared static curriculum TTS clips (<= 512 KB, bounded LRU).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import (
    DEFAULT_SPEECH_MODE,
    SPEECH_MODES,
    LearnerCourseState,
    Student,
    TtsAudioCache,
    effective_child_profile,
)
from app.stage_cards import build_active_block_card

REVISION_ID_059 = "059_two_way_speech_cache"
MAX_TTS_CACHE_BYTES = 512 * 1024  # 524,288 bytes
MAX_TTS_CACHE_ROWS = 5_000
MAX_CONTEXT_HINT_CHARS = 180
VALID_SURFACES = ("lesson", "warmup", "placement", "blind_exam")
UDL_AUTOPLAY_SUPPORTS = frozenset({"dyslexia_reading_friendly", "ell_language_support"})
CACHE_KEY_RE = re.compile(r"^[0-9a-f]{64}$")

VOICE_PRESETS: dict[str, dict[str, object]] = {
    "gentle_guide": {
        "id": "gentle_guide",
        "label": "Gentle Guide",
        "seed": 4101,
        "style_prompt": (
            "Warm, calm, reassuring human tutor voice; unhurried cadence, gentle encouraging "
            "inflection, zero sharp emphasis or theatrical urgency, clear articulation for a young learner."
        ),
        "flash_voice": "Emily_v3.1",
    },
    "warm_coach": {
        "id": "warm_coach",
        "label": "Warm Coach",
        "seed": 4102,
        "style_prompt": (
            "Friendly, upbeat human learning coach; clear natural conversational warmth, steady "
            "supportive energy, crisp consonants, encouraging without sounding childish."
        ),
        "flash_voice": "Eric_v3.1",
    },
    "calm_mentor": {
        "id": "calm_mentor",
        "label": "Calm Mentor",
        "seed": 4103,
        "style_prompt": (
            "Thoughtful, composed academic mentor; clear measured pacing, warm intellectual "
            "curiosity, natural pauses at clause boundaries."
        ),
        "flash_voice": "Luna_v3.1",
    },
    "storyteller": {
        "id": "storyteller",
        "label": "Storyteller",
        "seed": 4104,
        "style_prompt": (
            "Expressive, engaging audiobook narrator for young readers; vivid warmth, clear "
            "sentence rhythm, natural wonder on questions without exaggerated cartoon voices."
        ),
        "flash_voice": "Ava_v3.1",
    },
    "curious_explorer": {
        "id": "curious_explorer",
        "label": "Curious Explorer",
        "seed": 4105,
        "style_prompt": (
            "Bright, curious science and field-guide companion; observant friendly tone, crisp "
            "diction on technical terms, inviting and collaborative."
        ),
        "flash_voice": "Luca_v3.1",
    },
}


def resolve_voice_preset(
    persona: str | None = None,
    *,
    learning_support: str = "none",
    communication_tone: str = "warm_and_encouraging",
) -> str:
    """Deterministically map TutorProfile persona + UDL posture onto one of the 5 seed-pinned presets."""
    p = (persona or "").strip().lower()
    if (
        learning_support == "math_or_test_anxiety"
        or communication_tone == "calm_and_gentle"
        or p == "patient-explainer"
    ):
        return "gentle_guide"
    if p in {"socratic_mentor", "debate-moderator"}:
        return "calm_mentor"
    if p in {"storyteller", "wizard"}:
        return "storyteller"
    if p in {"explorer", "detective", "curious-co-explorer"}:
        return "curious_explorer"
    return "warm_coach"


def resolve_speech_policy(
    student: Student | None,
    *,
    course_state: LearnerCourseState | None = None,
    tutor_persona: str | None = None,
) -> dict:
    """Resolve effective 2-way speech policy under Kinder's Six-Level Precedence Lattice."""
    cp = effective_child_profile(student)
    child_mode = str(cp.get("speech_mode") or DEFAULT_SPEECH_MODE).strip().lower()
    if child_mode not in SPEECH_MODES:
        child_mode = DEFAULT_SPEECH_MODE

    locks = (
        course_state.parent_policy_locks
        if course_state is not None and isinstance(course_state.parent_policy_locks, dict)
        else {}
    )
    course_lock = str(locks.get("speech_mode") or "").strip().lower()
    locked_by_course = course_lock in SPEECH_MODES
    effective_mode = course_lock if locked_by_course else child_mode

    age = getattr(student, "age", None) if student is not None else None
    learning_support = str(cp.get("learning_support") or "none")
    communication_tone = str(cp.get("communication_tone") or "warm_and_encouraging")
    is_udl_audio = (age is not None and age <= 8) or (learning_support in UDL_AUTOPLAY_SUPPORTS)

    tts_enabled = effective_mode in {"two_way", "listen_only"}
    asr_enabled = effective_mode == "two_way"
    auto_play_replies = tts_enabled and is_udl_audio
    tts_speed = 0.9 if (tts_enabled and is_udl_audio) else 1.0
    preset = resolve_voice_preset(
        tutor_persona,
        learning_support=learning_support,
        communication_tone=communication_tone,
    )

    return {
        "speech_mode": effective_mode,
        "child_speech_mode": child_mode,
        "locked_by_course": locked_by_course,
        "tts_enabled": tts_enabled,
        "asr_enabled": asr_enabled,
        "auto_play_replies": auto_play_replies,
        "tts_speed": tts_speed,
        "voice_preset": preset,
    }


def _clean_text(raw: object) -> str:
    return " ".join(str(raw or "").split()).strip()


def _extract_visible_terms(card: dict | None) -> list[str]:
    """Pull strictly visible learner-safe titles/headings from a spoiler-stripped StageStimulusCard."""
    if not isinstance(card, dict):
        return []
    candidates: list[str] = []
    for key in ("block_title", "passage_title", "title"):
        val = _clean_text(card.get(key))
        if val:
            candidates.append(val)
    topics = card.get("topics")
    if isinstance(topics, list):
        idx = int(card.get("topic_index") or 0)
        if 0 <= idx < len(topics) and isinstance(topics[idx], dict):
            t_title = _clean_text(topics[idx].get("title"))
            if t_title:
                candidates.append(t_title)
    seen: set[str] = set()
    out: list[str] = []
    for item in candidates:
        low = item.lower()
        if low not in seen:
            seen.add(low)
            out.append(item)
    return out


def build_spoiler_safe_context_hint(
    *,
    surface: str,
    goal_title: str = "",
    active_block: dict | None = None,
    substep: str = "",
    node_title: str = "",
    block_state: dict | None = None,
) -> str:
    """Build a bounded, spoiler-quarantined ASR prompt hint across the 4 quarantine tiers."""
    surf = (surface or "lesson").strip().lower()
    course_clean = _clean_text(goal_title)
    base = f"Course: {course_clean}." if course_clean else ""

    # Tiers 3 & 4: Warmups, Placement & Blind Exams -> course title ONLY (zero target terms).
    if surf in {"warmup", "placement", "blind_exam"}:
        return base[:MAX_CONTEXT_HINT_CHARS]

    btype = _clean_text(active_block.get("type")) if isinstance(active_block, dict) else ""
    sub = _clean_text(substep) or _clean_text((block_state or {}).get("substep"))

    # Tier 2: Closed-book recall substep -> course title ONLY (zero node title or answer terms).
    if btype == "retrieval_check" and sub == "recall":
        return base[:MAX_CONTEXT_HINT_CHARS]

    # Tier 1: Open teaching & elaboration turns -> course + node title + visible card titles only.
    parts: list[str] = []
    if base:
        parts.append(base)
    topic_clean = _clean_text(node_title)
    if topic_clean:
        parts.append(f"Topic: {topic_clean}.")
    card = build_active_block_card(active_block, substep=sub, state=block_state) if active_block else None
    visible_terms = _extract_visible_terms(card)
    if visible_terms:
        parts.append("Terms: " + ", ".join(visible_terms) + ".")

    hint = " ".join(parts).strip()
    if len(hint) > MAX_CONTEXT_HINT_CHARS:
        hint = hint[: MAX_CONTEXT_HINT_CHARS - 1].rstrip() + "."
    return hint


def get_tts_cache_entry(db: Session, cache_key: str) -> TtsAudioCache | None:
    if not CACHE_KEY_RE.fullmatch(cache_key or ""):
        return None
    row = db.get(TtsAudioCache, cache_key)
    if row is None:
        return None
    row.hit_count = int(row.hit_count or 0) + 1
    row.last_accessed_at = datetime.now(timezone.utc)
    db.flush()
    return row


def put_tts_cache_entry(
    db: Session,
    *,
    cache_key: str,
    model: str,
    voice_preset: str,
    speed: str,
    mime_type: str,
    audio_bytes: bytes,
    max_rows: int = MAX_TTS_CACHE_ROWS,
) -> TtsAudioCache:
    if not CACHE_KEY_RE.fullmatch(cache_key or ""):
        raise ValueError("cache_key must be a 64-char lowercase SHA-256 hex digest.")
    size = len(audio_bytes)
    if size <= 0 or size > MAX_TTS_CACHE_BYTES:
        raise ValueError(f"TTS cache entry must be 1..{MAX_TTS_CACHE_BYTES} bytes.")

    now = datetime.now(timezone.utc)
    existing = db.get(TtsAudioCache, cache_key)
    if existing is not None:
        existing.model = model[:120]
        existing.voice_preset = voice_preset[:40]
        existing.speed = speed[:8]
        existing.mime_type = mime_type[:32]
        existing.byte_length = size
        existing.audio_bytes = audio_bytes
        existing.last_accessed_at = now
        db.flush()
        row = existing
    else:
        row = TtsAudioCache(
            cache_key=cache_key,
            model=model[:120],
            voice_preset=voice_preset[:40],
            speed=speed[:8],
            mime_type=mime_type[:32],
            byte_length=size,
            audio_bytes=audio_bytes,
            hit_count=0,
            created_at=now,
            last_accessed_at=now,
        )
        db.add(row)
        db.flush()

    # Enforce bounded LRU cap cleanly.
    total = db.scalar(select(func.count(TtsAudioCache.cache_key))) or 0
    if total > max_rows:
        overflow = total - max_rows
        evict_keys = db.scalars(
            select(TtsAudioCache.cache_key)
            .where(TtsAudioCache.cache_key != cache_key)
            .order_by(TtsAudioCache.last_accessed_at.asc(), TtsAudioCache.created_at.asc())
            .limit(overflow)
        ).all()
        if evict_keys:
            db.execute(delete(TtsAudioCache).where(TtsAudioCache.cache_key.in_(evict_keys)))
            db.flush()

    return row
