"""Slice 1 E2E TDD tests: Speech policy, Alembic 059, spoiler-safe ASR context, TTS cache & token usage."""

from __future__ import annotations

import hashlib
import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal, engine
from app.main import app
from app.models import KcGoal, KcNode, KcSession, LearnerCourseState, Student, TutorTokenUsage

client = TestClient(app)


def _make_student(
    db,
    *,
    age: int = 12,
    learning_support: str = "none",
    communication_tone: str = "warm_and_encouraging",
    speech_mode: str = "two_way",
) -> Student:
    suffix = uuid.uuid4().hex[:8]
    student = Student(
        slug=f"speech-{suffix}",
        display_name=f"Speech Learner {suffix}",
        age=age,
        child_profile={
            "learning_support": learning_support,
            "communication_tone": communication_tone,
            "speech_mode": speech_mode,
        },
    )
    db.add(student)
    db.flush()
    return student


def _make_course_and_node(db) -> tuple[KcGoal, KcNode]:
    suffix = uuid.uuid4().hex[:8]
    node = KcNode(
        code=f"speech-kc-{suffix}",
        title="Sea Otter Trophic Cascades",
        core_truth="SECRET_CORE_TRUTH_KEYSTONE_PREDATOR_EXACT_ANSWER",
        prerequisite_codes=[],
        blocks=[
            {
                "id": "b_exp",
                "type": "explanation",
                "data": {
                    "block_title": "Kelp Forest Balance",
                    "topics": [
                        {
                            "title": "Urchin Barrens",
                            "explanation": "When sea otters vanish, purple sea urchins overgraze giant kelp.",
                            "examples_or_analogies": "Think of a garden without ladybugs.",
                        }
                    ],
                },
            },
            {
                "id": "b_ret",
                "type": "retrieval_check",
                "data": {
                    "recall_prompt": "Explain what happens without sea otters.",
                    "expected_fact": "SECRET_RECALL_EXPECTED_FACT_URCHIN",
                },
            },
        ],
    )
    db.add(node)
    db.flush()
    goal = KcGoal(
        code=f"speech-goal-{suffix}",
        title="Living Ecosystems",
        description="Ecosystem food webs",
        audience="9-11",
        kind="mastery",
        target_kc_ids=[str(node.id)],
        ready=True,
    )
    db.add(goal)
    db.flush()
    return goal, node


def test_speech_default_and_udl_autoplay() -> None:
    from app.speech_policy import REVISION_ID_059, resolve_speech_policy

    assert len(REVISION_ID_059) <= 32
    schema = inspect(engine)
    assert schema.has_table("tts_audio_cache")

    db = SessionLocal()
    try:
        young = _make_student(db, age=7)
        dyslexic = _make_student(db, age=12, learning_support="dyslexia_reading_friendly")
        ell = _make_student(db, age=13, learning_support="ell_language_support")
        anxious = _make_student(db, age=11, learning_support="math_or_test_anxiety")
        standard = _make_student(db, age=12)
        db.commit()

        p_young = resolve_speech_policy(young, tutor_persona="coach")
        assert p_young["speech_mode"] == "two_way"
        assert p_young["tts_enabled"] is True
        assert p_young["asr_enabled"] is True
        assert p_young["auto_play_replies"] is True
        assert p_young["tts_speed"] == 0.9
        assert p_young["voice_preset"] == "warm_coach"

        p_dys = resolve_speech_policy(dyslexic, tutor_persona="socratic_mentor")
        assert p_dys["auto_play_replies"] is True
        assert p_dys["tts_speed"] == 0.9
        assert p_dys["voice_preset"] == "calm_mentor"

        p_ell = resolve_speech_policy(ell, tutor_persona="storyteller")
        assert p_ell["auto_play_replies"] is True
        assert p_ell["tts_speed"] == 0.9
        assert p_ell["voice_preset"] == "storyteller"

        p_anx = resolve_speech_policy(anxious, tutor_persona="tactical-coach")
        assert p_anx["voice_preset"] == "gentle_guide"
        assert p_anx["auto_play_replies"] is False
        assert p_anx["tts_speed"] == 1.0

        p_std = resolve_speech_policy(standard, tutor_persona="explorer")
        assert p_std["auto_play_replies"] is False
        assert p_std["tts_speed"] == 1.0
        assert p_std["voice_preset"] == "curious_explorer"
    finally:
        db.close()


def test_parent_lock_overrides_child_speech_mode() -> None:
    from app.parent_copilot import normalize_parent_locks
    from app.speech_policy import resolve_speech_policy

    db = SessionLocal()
    try:
        student = _make_student(db, age=8, speech_mode="two_way")
        goal, _ = _make_course_and_node(db)
        course_state = LearnerCourseState(
            student_id=student.id,
            goal_id=goal.id,
            course_mode="mastery",
            parent_policy_locks=normalize_parent_locks({"speech_mode": "listen_only"}),
        )
        db.add(course_state)
        db.commit()

        p_listen = resolve_speech_policy(student, course_state=course_state)
        assert p_listen["speech_mode"] == "listen_only"
        assert p_listen["tts_enabled"] is True
        assert p_listen["asr_enabled"] is False
        assert p_listen["auto_play_replies"] is True
        assert p_listen["locked_by_course"] is True

        course_state.parent_policy_locks = normalize_parent_locks(
            {"speech_mode": "off"}, course_state.parent_policy_locks
        )
        db.commit()
        p_off = resolve_speech_policy(student, course_state=course_state)
        assert p_off["speech_mode"] == "off"
        assert p_off["tts_enabled"] is False
        assert p_off["asr_enabled"] is False
        assert p_off["auto_play_replies"] is False

        # Clearing course lock reverts to child profile ("two_way")
        course_state.parent_policy_locks = normalize_parent_locks(
            {"speech_mode": None}, course_state.parent_policy_locks
        )
        db.commit()
        p_restored = resolve_speech_policy(student, course_state=course_state)
        assert p_restored["speech_mode"] == "two_way"
        assert p_restored["asr_enabled"] is True
        assert p_restored["locked_by_course"] is False
    finally:
        db.close()


def test_asr_context_hint_spoiler_quarantine() -> None:
    db = SessionLocal()
    try:
        student = _make_student(db, age=10)
        goal, node = _make_course_and_node(db)

        # Open teaching turn (explanation block, id="b_exp")
        sess_open = KcSession(
            student_id=student.id,
            goal_id=goal.id,
            kc_id=node.id,
            step=0,
            active_block_id="b_exp",
            active_block_state={"substep": "explain", "topic_index": 0},
        )
        # Closed-book recall turn (retrieval_check block, id="b_ret", substep="recall")
        sess_recall = KcSession(
            student_id=student.id,
            goal_id=goal.id,
            kc_id=node.id,
            step=1,
            active_block_id="b_ret",
            active_block_state={"substep": "recall"},
        )
        db.add_all([sess_open, sess_recall])
        db.commit()

        # 1. Open teaching turn allows course + visible topic terms, never core_truth
        r_open = client.get(
            "/kc/speech/context",
            params={
                "student_id": str(student.id),
                "course_id": str(goal.id),
                "session_id": str(sess_open.id),
                "surface": "lesson",
            },
        )
        assert r_open.status_code == 200, r_open.text
        open_data = r_open.json()
        assert "Living Ecosystems" in open_data["context_hint"]
        assert "Sea Otter" in open_data["context_hint"] or "Kelp Forest" in open_data["context_hint"]
        assert "SECRET_CORE_TRUTH" not in open_data["context_hint"]
        assert "SECRET_RECALL_EXPECTED_FACT" not in open_data["context_hint"]
        assert len(open_data["context_hint"]) <= 180

        # 2. Closed-book retrieval_check:recall emits ONLY course title (0 spoilers)
        r_recall = client.get(
            "/kc/speech/context",
            params={
                "student_id": str(student.id),
                "course_id": str(goal.id),
                "session_id": str(sess_recall.id),
                "surface": "lesson",
            },
        )
        assert r_recall.status_code == 200, r_recall.text
        assert r_recall.json()["context_hint"] == "Course: Living Ecosystems."

        # 3. Warmup, Placement & Blind Exam emit ONLY course title
        for surface in ("warmup", "placement", "blind_exam"):
            resp = client.get(
                "/kc/speech/context",
                params={
                    "student_id": str(student.id),
                    "course_id": str(goal.id),
                    "surface": surface,
                },
            )
            assert resp.status_code == 200, resp.text
            hint = resp.json()["context_hint"]
            assert hint == "Course: Living Ecosystems.", f"Spoiler leak on {surface}: {hint}"
            assert "Sea Otter" not in hint
            assert "SECRET_" not in hint
    finally:
        db.close()


def test_tts_audio_cache_roundtrip_and_lru_bound() -> None:
    from app.speech_policy import put_tts_cache_entry

    key = hashlib.sha256(f"test-tts-clip-{uuid.uuid4()}".encode()).hexdigest()
    payload = b"ID3\x03\x00\x00\x00\x00\x00\x00FAKE_MP3_BYTES_12345"

    # Miss first
    r_miss = client.get(f"/kc/speech/tts-cache/{key}")
    assert r_miss.status_code == 404

    # Oversized (>512 KB) rejected with 413
    r_big = client.put(
        f"/kc/speech/tts-cache/{key}",
        content=b"x" * (512 * 1024 + 1),
        headers={
            "Content-Type": "audio/mpeg",
            "X-TTS-Model": "qwen/qwen-audio-3.1-tts-next",
            "X-TTS-Preset": "warm_coach",
            "X-TTS-Speed": "1.00",
        },
    )
    assert r_big.status_code == 413

    # Valid store & hit
    r_put = client.put(
        f"/kc/speech/tts-cache/{key}",
        content=payload,
        headers={
            "Content-Type": "audio/mpeg",
            "X-TTS-Model": "qwen/qwen-audio-3.1-tts-next",
            "X-TTS-Preset": "warm_coach",
            "X-TTS-Speed": "1.00",
        },
    )
    assert r_put.status_code == 200, r_put.text
    assert r_put.json()["byte_length"] == len(payload)

    r_hit = client.get(f"/kc/speech/tts-cache/{key}")
    assert r_hit.status_code == 200
    assert r_hit.content == payload
    assert r_hit.headers.get("x-tts-cache") == "HIT"

    # Bounded LRU eviction helper enforces max_rows cleanly
    db = SessionLocal()
    try:
        extra_keys = [hashlib.sha256(f"lru-{i}-{uuid.uuid4()}".encode()).hexdigest() for i in range(4)]
        for k in extra_keys:
            put_tts_cache_entry(
                db,
                cache_key=k,
                model="qwen/qwen-audio-3.1-tts-next",
                voice_preset="warm_coach",
                speed="1.00",
                mime_type="audio/mpeg",
                audio_bytes=b"ID3DATA",
                max_rows=3,
            )
        db.commit()
        from sqlalchemy import func, select
        from app.models import TtsAudioCache

        total = db.scalar(select(func.count(TtsAudioCache.cache_key)))
        assert total is not None and total <= 3
    finally:
        db.close()


def test_token_usage_accepts_non_session_tts_and_asr() -> None:
    from app.token_usage import MODEL_TOKEN_PRICES

    assert MODEL_TOKEN_PRICES["qwen/qwen-audio-3.1-tts-next"] == (
        Decimal("0.93"),
        Decimal("0.93"),
        Decimal("1.87"),
    )
    assert MODEL_TOKEN_PRICES["qwen/qwen-audio-3.1-tts-flash"] == (
        Decimal("0.23"),
        Decimal("0.23"),
        Decimal("1.87"),
    )
    assert MODEL_TOKEN_PRICES["qwen/qwen-audio-3.1-asr-flash"] == (
        Decimal("0.15"),
        Decimal("0.15"),
        Decimal("0.47"),
    )

    db = SessionLocal()
    try:
        student = _make_student(db, age=10)
        goal, _ = _make_course_and_node(db)
        db.commit()

        # Non-session tts and asr succeed with session_id=None
        for kind, model in (
            ("tts", "qwen/qwen-audio-3.1-tts-next"),
            ("asr", "qwen/qwen-audio-3.1-asr-flash"),
        ):
            r = client.post(
                "/kc/speech/usage",
                json={
                    "student_id": str(student.id),
                    "course_id": str(goal.id),
                    "kind": kind,
                    "model": model,
                    "input_tokens": 120,
                    "output_tokens": 350,
                    "cached_tokens": 0,
                },
            )
            assert r.status_code == 200, r.text
            row = r.json()
            assert row["kind"] == kind
            assert row["session_id"] is None
            assert row["total_tokens"] == 470

        # Chat kinds ('answer') STILL enforce session_id IS NOT NULL at the DB constraint
        bad_row = TutorTokenUsage(
            student_id=student.id,
            session_id=None,
            course_id=goal.id,
            kind="answer",
            model="gpt-4.1",
            input_tokens=10,
            output_tokens=10,
            cached_tokens=0,
            total_tokens=20,
        )
        db.add(bad_row)
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()
    finally:
        db.close()
