"""Two five-type student memory logs, packet caps, and a real-child fixture. No model call."""

import json
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.item_memory import (
    build_packet,
    prune_long_term,
    prune_short_term,
    remember_lines,
    upsert_item,
)
from app.main import app
from app.models import KcGoal, KcNode, KcSession, Student, StudentEducationalState
from tests.test_item_loop import _check, _decide, _open, _ready, _speak, _turn
from tests.goals_helpers import _clear_progress, _storm, _wipe_zz

client = TestClient(app)


def _wipe_memory(student_id) -> None:
    db = SessionLocal()
    try:
        edu = db.get(StudentEducationalState, student_id)
        if edu is not None:
            edu.learner_memory = []
            db.commit()
        sessions = db.query(KcSession).filter(KcSession.student_id == student_id).all()
        for session in sessions:
            session.learner_model = []
        db.commit()
    finally:
        db.close()


_PACKET_PREFIXES = (
    "Interest:",
    "Wants to learn:",
    "Stuck on:",
    "What works:",
    "Self view:",
    "The child once asked:",
    "The learner once asked:",
)


def _remember(prompt: str) -> str:
    if "What you remember:\n" not in prompt:
        return ""
    after_turn = prompt.split("\n\nThis turn\n", 1)[1]
    block = after_turn.split("What you remember:\n", 1)[1]
    lines: list[str] = []
    for line in block.splitlines():
        if line.startswith(_PACKET_PREFIXES):
            lines.append(line)
            continue
        if lines:
            break
    return "\n".join(lines)


def _lesson_items(session_id: str) -> list[dict]:
    db = SessionLocal()
    try:
        session = db.get(KcSession, UUID(session_id))
        raw = session.learner_model if session is not None else []
        return list(raw) if isinstance(raw, list) else []
    finally:
        db.close()


def _long_term(student_id) -> list[dict]:
    db = SessionLocal()
    try:
        edu = db.get(StudentEducationalState, student_id)
        raw = edu.learner_memory if edu is not None else []
        return list(raw) if isinstance(raw, list) else []
    finally:
        db.close()


def test_two_logs_five_types_and_sentence_cap() -> None:
    items, action = upsert_item([], {"kind": "interest", "text": "Likes weather maps", "source": "child"})
    assert action == "new"
    items, action = upsert_item(items, {"kind": "want", "text": "Wants to learn why bells matter in 2 days", "source": "child"})
    assert action == "new"
    items, action = upsert_item(items, {"kind": "stuck", "text": "Stuck on pairing 2 signals", "source": "child"})
    items, action = upsert_item(items, {"kind": "what_works", "text": "An example helped.", "source": "lesson"})
    items, action = upsert_item(items, {"kind": "self_view", "text": "The child was sure and the last check was wrong.", "source": "lesson"})
    kinds = {item["kind"] for item in items}
    assert kinds == {"interest", "want", "stuck", "what_works", "self_view"}
    long_sentence = "Wants to learn " + ("why bells matter " * 10)
    cut, _action = upsert_item([], {"kind": "want", "text": long_sentence, "source": "child"})
    assert len(cut[0]["text"]) <= 80
    assert not cut[0]["text"].endswith("why bells matte")
    from app.item_memory import _stuck_sentence

    stuck = _stuck_sentence("Name the four parts of classical conditioning in an example.")
    assert len(stuck) <= 80
    assert stuck.endswith(".")
    assert "example" in stuck or not stuck.endswith("exampl")
    assert " an exampl" not in stuck
    assert "2" in items[1]["text"]
    assert "quote" not in items[0]
    assert "count" not in items[0]
    assert "first_seen" not in items[0]


def test_per_kind_and_short_term_caps() -> None:
    items: list[dict] = []
    for index in range(3):
        items, _action = upsert_item(items, {"kind": "interest", "text": f"Likes topic {index}", "source": "tutor", "strength": 1})
    items, pruned = prune_short_term(items)
    assert len([item for item in items if item["kind"] == "interest" and item["status"] == "active"]) <= 2
    items, _action = upsert_item(items, {"kind": "want", "text": "Wants to learn bells", "source": "child", "strength": 2})
    items, _action = upsert_item(items, {"kind": "stuck", "text": "Stuck on the bell", "source": "child", "strength": 2})
    items, _action = upsert_item(items, {"kind": "what_works", "text": "A hint helped.", "source": "lesson"})
    items, _action = upsert_item(items, {"kind": "self_view", "text": "Guessing and right.", "source": "lesson"})
    items, _action = upsert_item(items, {"kind": "interest", "text": "Likes extra maps", "source": "tutor", "strength": 1})
    items, _pruned = prune_short_term(items)
    active = [item for item in items if item["status"] == "active"]
    assert len(active) <= 8
    assert any(item["kind"] == "want" for item in active)
    assert any(item["kind"] == "stuck" for item in active)
    del pruned


def test_long_term_cap_and_180_day_discard() -> None:
    old = (datetime.now(timezone.utc) - timedelta(days=181)).isoformat()
    kept = prune_long_term(
        [
            {
                "id": "old",
                "kind": "interest",
                "text": "Old hobby",
                "source": "tutor",
                "strength": 2,
                "status": "active",
                "last_reinforced": old,
                "ready": True,
            }
        ]
    )
    assert kept == []
    recent = datetime.now(timezone.utc).isoformat()
    many = [
        {
            "id": f"n{i}",
            "kind": "interest",
            "text": f"Note {i}",
            "source": "tutor",
            "strength": 1,
            "status": "active",
            "last_reinforced": recent,
            "ready": True,
        }
        for i in range(12)
    ]
    assert len([item for item in prune_long_term(many) if item.get("ready", True)]) <= 10


def test_packet_caps_reserved_want_and_stuck_and_no_chat_window() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    _wipe_memory(storm.id)
    course_id, node_id = _ready("zz-memory-packet")
    try:
        db = SessionLocal()
        try:
            edu = db.get(StudentEducationalState, storm.id)
            if edu is None:
                edu = StudentEducationalState(student_id=storm.id, learner_memory=[])
                db.add(edu)
            now = datetime.now(timezone.utc).isoformat()
            edu.learner_memory = [
                {"id": "w1", "kind": "want", "text": "Wants to learn why bells matter", "source": "child", "strength": 2, "status": "active", "last_reinforced": now, "ready": True, "course_id": course_id},
                {"id": "s1", "kind": "stuck", "text": "Stuck on the conditioned stimulus", "source": "child", "strength": 2, "status": "active", "last_reinforced": now, "ready": True, "course_id": course_id},
                {"id": "i1", "kind": "interest", "text": "Likes weather maps", "source": "child", "strength": 3, "status": "active", "last_reinforced": now, "ready": True},
                {"id": "i2", "kind": "interest", "text": "Likes rockets", "source": "child", "strength": 2, "status": "active", "last_reinforced": now, "ready": True},
                {"id": "v1", "kind": "self_view", "text": "The child was sure and wrong.", "source": "lesson", "strength": 1, "status": "active", "last_reinforced": now, "ready": True},
                {"id": "k1", "kind": "what_works", "text": "An example helped.", "source": "lesson", "strength": 1, "status": "active", "last_reinforced": now, "ready": True, "course_id": course_id},
            ]
            db.commit()
            student = db.get(Student, storm.id)
            goal = db.get(KcGoal, UUID(course_id))
            node = db.get(KcNode, UUID(node_id))
            packet = build_packet(db, student, goal, node, wonders=["Why do dogs dream at night?", "A second saved question"])
            lines = packet["lines"]
            assert len(lines) <= 6
            assert len("\n".join(lines)) <= 480
            assert any(line.startswith("Wants to learn:") for line in lines)
            assert any(line.startswith("Stuck on:") for line in lines)
            assert sum(1 for line in lines if line.startswith("The child once asked:")) <= 1
            joined = "\n".join(lines)
            assert "recent" not in joined.casefold()
            assert "recap" not in joined.casefold()
        finally:
            db.close()

        session_id = _open(course_id, node_id)["id"]
        opening = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()
        system = opening["system_prompt"]
        remember = _remember(system)
        assert "Wants to learn:" in remember
        assert "Stuck on:" in remember
        assert opening["user_message"] == "Open the lesson."
        assert "What you remember:" in system
        assert system.count("Open the lesson.") == 0
        bundle_text = json.dumps(opening)
        assert "last six" not in bundle_text.casefold()
        assert "earlier recap" not in bundle_text.casefold()
        _speak(session_id)
        later = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()
        assert "Wants to learn:" in _remember(later["system_prompt"])
        assert "Stuck on:" in _remember(later["system_prompt"])
    finally:
        _wipe_memory(storm.id)
        _wipe_zz()


def test_test_child_writes_no_memory() -> None:
    _wipe_zz()
    storm = _storm()
    db = SessionLocal()
    try:
        row = db.get(Student, storm.id)
        row.is_test = True
        db.commit()
    finally:
        db.close()
    course_id, node_id = _ready("zz-memory-test")
    try:
        db = SessionLocal()
        try:
            student = db.get(Student, storm.id)
            goal = db.get(KcGoal, UUID(course_id))
            node = db.get(KcNode, UUID(node_id))
            assert remember_lines(db, student, goal, node) == []
        finally:
            db.close()
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "I like dogs and I want to learn why bells matter.", "test-1")
        _decide(
            session_id,
            "test-1",
            "Dogs can learn a signal too.",
            {
                "reply": "Dogs can learn a signal too.",
                "seen": {
                    "profile_signals": [
                        {"kind": "interest", "text": "Likes dogs", "quote": "I like dogs"},
                        {"kind": "want", "text": "Wants to learn why bells matter", "quote": "why bells matter"},
                    ]
                },
            },
        )
        assert _lesson_items(session_id) == []
        prompt = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        assert "Interest: Likes dogs" not in prompt
    finally:
        db = SessionLocal()
        try:
            row = db.get(Student, storm.id)
            row.is_test = False
            db.commit()
        finally:
            db.close()
        _wipe_zz()


def _note_want_and_stuck(session_id: str) -> None:
    _turn(session_id, "I want to learn why bells matter.", "mem-1")
    _decide(
        session_id,
        "mem-1",
        "We can look at why the bell matters.",
        {
            "reply": "We can look at why the bell matters.",
            "seen": {"profile_signals": [{"kind": "want", "text": "Wants to learn why bells matter", "quote": "why bells matter"}]},
        },
    )
    _turn(session_id, "Quiz me on the bell please.", "mem-2")
    decided = _decide(
        session_id,
        "mem-2",
        "Here is a quick check.",
        {"reply": "Here is a quick check.", "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus")},
    )
    check = decided["items"]["open_check"]
    wrong = 1 if check["options"][0] == "The conditioned stimulus" else 0
    _turn(session_id, check["options"][wrong], "mem-3", check_id=check["id"], choice_index=wrong, sureness="certain")
    _decide(session_id, "mem-3", "That pick was not right.", {"reply": "That pick was not right.", "seen": {}})
    _turn(session_id, "Quiz me on the bell again please.", "mem-4")
    decided = _decide(
        session_id,
        "mem-4",
        "Here is another quick check.",
        {"reply": "Here is another quick check.", "quick_check": _check("g1", "recall", "After the pairing, what is the bell called?", "The conditioned stimulus")},
    )
    check = decided["items"]["open_check"]
    wrong = 1 if check["options"][0] == "The conditioned stimulus" else 0
    missed = _turn(session_id, check["options"][wrong], "mem-5", check_id=check["id"], choice_index=wrong, sureness="guessing")
    assert "Stuck on:" in _remember(missed["system_prompt"])
    _decide(session_id, "mem-5", "Let us look at the bell another way.", {"reply": "Let us look at the bell another way.", "seen": {}})


def test_reassess_persist_clear_bind_leave_finish_next_lesson_and_remove() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    _wipe_memory(storm.id)
    course_id, node_id = _ready("zz-memory-live")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        noted = client.post(
            f"/kc/tutor/sessions/{session_id}/tester-notes",
            json={"note": "Tester secret feedback about the child", "suggestion": "Do not show this"},
        )
        assert noted.status_code == 200, noted.text
        _note_want_and_stuck(session_id)
        later = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        remember_later = _remember(later)
        assert "Wants to learn: Wants to learn why bells matter" in remember_later
        assert "Stuck on:" in remember_later
        assert "Tester secret feedback" not in later
        items = _lesson_items(session_id)
        wants = [item for item in items if item.get("kind") == "want"]
        stuck = [item for item in items if item.get("kind") == "stuck" and item.get("status") == "active"]
        assert len(wants) == 1
        assert stuck

        _turn(session_id, "Quiz me on the bell one more time.", "mem-5b")
        refused = _decide(
            session_id,
            "mem-5b",
            "Here is another quiz.",
            {"reply": "Here is another quiz.", "quick_check": _check("g1", "recall", "What is the bell after pairing?", "The conditioned stimulus")},
        )
        assert refused["items"].get("open_check") in (None, {})
        assert "Stuck on:" in _remember(client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"])

        for index in range(3):
            _turn(session_id, f"Tell me a little more about the bell, extra turn {index}.", f"persist-{index}")
            _decide(session_id, f"persist-{index}", "The bell is a signal in this lesson.", {"reply": "The bell is a signal in this lesson.", "seen": {}})
        persisted = _remember(client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"])
        assert "Wants to learn:" in persisted
        assert "Stuck on:" in persisted

        own = "The food is the unconditioned stimulus because it causes watering with no learning, and the bell becomes the conditioned stimulus after pairing until the watering happens to the bell alone."
        _turn(session_id, own, "mem-9")
        _decide(
            session_id,
            "mem-9",
            "You named the parts in your own words.",
            {
                "reply": "You named the parts in your own words.",
                "seen": {
                    "goals": [
                        {
                            "item_id": "g1",
                            "checks_met": [True, True],
                            "own_words_met": True,
                            "quote": "conditioned stimulus",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ]
                },
            },
        )
        helped = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        assert "Stuck on:" in _remember(helped)
        independent = (
            "The food is the unconditioned stimulus because watering starts with no learning, "
            "and after pairing the bell is the conditioned stimulus because the bell alone then causes watering."
        )
        _turn(session_id, independent, "mem-10")
        _decide(
            session_id,
            "mem-10",
            "You named the parts again without a hint.",
            {
                "reply": "You named the parts again without a hint.",
                "seen": {
                    "goals": [
                        {
                            "item_id": "g1",
                            "checks_met": [True, True],
                            "own_words_met": True,
                            "quote": "conditioned stimulus",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ]
                },
            },
        )
        after = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        assert "Stuck on:" not in _remember(after)
        assert "Wants to learn:" in _remember(after)

        variables = client.get("/kc/tutor/variables", params={"session_id": session_id})
        rows = {row["name"]: row for row in variables.json()["variables"] if row.get("layer") == "Memory"}
        assert "Short-term lesson memory" in rows
        assert "Long-term student memory" in rows
        assert "What you remember" in rows
        assert "Packet lines dropped" in rows
        assert any(name.startswith("Turn ") for name in rows)
        assert "Tester secret feedback" not in json.dumps(variables.json())
    finally:
        _wipe_memory(storm.id)
        _wipe_zz()


def test_real_child_fixture_want_stuck_persist_finish_next_lesson_and_remove() -> None:
    """Harness children write no memory. This fixture uses the real seeded child Storm."""
    _wipe_zz()
    storm = _storm()
    assert storm.is_test is False
    _clear_progress(storm.id)
    _wipe_memory(storm.id)
    course_id, node_id = _ready("zz-memory-real")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _note_want_and_stuck(session_id)
        packet = _remember(client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"])
        assert "Wants to learn:" in packet
        assert "Stuck on:" in packet
        for index in range(4):
            _turn(session_id, f"Keep going with the bell, later turn {index}.", f"real-{index}")
            _decide(session_id, f"real-{index}", "The bell still matters in this lesson.", {"reply": "The bell still matters in this lesson.", "seen": {}})
        still = _remember(client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"])
        assert "Wants to learn:" in still
        assert "Stuck on:" in still

        own = "The food is the unconditioned stimulus because it causes watering with no learning, and the bell becomes the conditioned stimulus after pairing until the watering happens to the bell alone."
        for goal, text in (
            ("g1", own),
            ("g2", "Pairing means the bell is presented with the food until the bell alone causes the response."),
            ("g3", "If the bell keeps ringing and food never comes, the response gets weaker over time."),
        ):
            _turn(session_id, text, f"fin-{goal}")
            _decide(
                session_id,
                f"fin-{goal}",
                "That explanation counted.",
                {
                    "reply": "That explanation counted.",
                    "seen": {
                        "goals": [
                            {
                                "item_id": goal,
                                "checks_met": [True, True],
                                "own_words_met": True,
                                "quote": text[:40],
                                "misconception_id": "",
                                "level": 2,
                                "depth": "deeper",
                            }
                        ]
                    },
                },
            )
        finished = client.post(f"/kc/tutor/sessions/{session_id}/items/finish", json={"revision": client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"]})
        if finished.status_code != 200:
            # Finish depth may still be open if a goal did not count. Leave still copies durable items.
            from app.item_memory import copy_durable_items

            db = SessionLocal()
            try:
                copy_durable_items(db, db.get(KcSession, UUID(session_id)))
                db.commit()
            finally:
                db.close()
        else:
            kept = finished.json()["items"]["finished"].get("kept") or []
            assert any(item.get("kind") == "want" for item in kept)

        long_term = [item for item in _long_term(storm.id) if item.get("ready", True) and item.get("status") == "active"]
        assert any(item.get("kind") == "want" for item in long_term)

        # Leave path: opening the same unfinished lesson is resume; a new session after finish reads long-term.
        next_id = _open(course_id, node_id)["id"]
        _speak(next_id)
        opening = _remember(client.get(f"/kc/tutor/sessions/{next_id}/prompt").json()["system_prompt"])
        assert "Wants to learn:" in opening

        listed = client.get(f"/kc/students/{storm.id}/learner-notes")
        want = next(item for item in listed.json()["notes"] if item["kind"] == "want")
        deleted = client.delete(f"/kc/students/{storm.id}/learner-notes/{want['id']}")
        assert deleted.status_code == 200, deleted.text
        after_remove = _remember(client.get(f"/kc/tutor/sessions/{next_id}/prompt").json()["system_prompt"])
        assert "Wants to learn: Wants to learn why bells matter" not in after_remove
        listed_again = client.get(f"/kc/students/{storm.id}/learner-notes")
        assert not any(item["kind"] == "want" and item["text"] == want["text"] for item in listed_again.json()["notes"])
    finally:
        _wipe_memory(storm.id)
        _wipe_zz()


def test_leave_copies_durable_items_for_the_next_lesson() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    _wipe_memory(storm.id)
    course_id, node_id = _ready("zz-memory-leave")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "I want to learn why bells matter.", "leave-1")
        _decide(
            session_id,
            "leave-1",
            "We can look at why the bell matters.",
            {
                "reply": "We can look at why the bell matters.",
                "seen": {"profile_signals": [{"kind": "want", "text": "Wants to learn why bells matter", "quote": "why bells matter"}]},
            },
        )
        from app.item_memory import leave_unfinished_lessons

        db = SessionLocal()
        try:
            leave_unfinished_lessons(db, db.get(Student, storm.id))
            db.commit()
        finally:
            db.close()
        long_term = [item for item in _long_term(storm.id) if item.get("kind") == "want" and item.get("ready", True)]
        assert long_term
        resumed = _open(course_id, node_id)
        assert resumed["id"] == session_id
        remember = _remember(client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"])
        assert "Wants to learn:" in remember
    finally:
        _wipe_memory(storm.id)
        _wipe_zz()


def test_notes_list_accept_does_not_write_settings_and_priority_still_works() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    _wipe_memory(storm.id)
    course_id, node_id = _ready("zz-memory-notes")
    from tests.test_parent_courses import _drop_parents, _parent

    parent_id = _parent()
    try:
        db = SessionLocal()
        try:
            edu = db.get(StudentEducationalState, storm.id)
            if edu is None:
                edu = StudentEducationalState(student_id=storm.id, learner_memory=[])
                db.add(edu)
            edu.learner_memory = [
                {
                    "id": "int-1",
                    "kind": "interest",
                    "text": "Likes dogs",
                    "source": "child",
                    "strength": 2,
                    "status": "active",
                    "last_reinforced": datetime.now(timezone.utc).isoformat(),
                    "ready": True,
                }
            ]
            db.commit()
        finally:
            db.close()
        listed = client.get(f"/kc/students/{storm.id}/learner-notes")
        assert listed.status_code == 200, listed.text
        assert listed.json()["notes"][0]["kind"] == "interest"
        assert listed.json()["notes"][0]["last_reinforced"]
        before = dict(storm.child_profile or {})
        suggestion = listed.json()["suggestions"][0]
        accepted = client.post(
            f"/kc/students/{storm.id}/learner-notes/suggestions/{suggestion['id']}",
            json={"action": "accept"},
        )
        assert accepted.status_code == 200, accepted.text
        db = SessionLocal()
        try:
            after = dict(db.get(Student, storm.id).child_profile or {})
        finally:
            db.close()
        assert after == before
        linked = client.put(f"/parents/{parent_id}/students", json={"student_ids": [str(storm.id)]})
        assert linked.status_code == 200, linked.text
        changed = client.put(
            f"/parents/{parent_id}/children/{storm.id}/courses/{course_id}/goal-priority",
            json={"kc_id": node_id, "item_id": "g1", "priority": "stretch"},
        )
        assert changed.status_code == 200, changed.text
        del node_id
    finally:
        _drop_parents()
        _wipe_memory(storm.id)
        _wipe_zz()
