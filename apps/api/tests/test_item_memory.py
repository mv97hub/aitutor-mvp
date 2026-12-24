"""Learner notes, goal priority, and the Graph-2 adapter. No model call."""

import json
from uuid import UUID

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.graph2.items_adapter import adapt_goals_session, judge_spec
from app.graph2.signals import analyze_component_close
from app.item_memory import fade_long_term, learner_brief, promote_notes, upsert_item
from app.main import app
from app.models import KcGoal, KcNode, KcSession, Student, StudentEducationalState
from tests.test_item_creator import FIXTURE
from tests.test_item_loop import _check, _decide, _open, _ready, _speak, _turn
from tests.test_kc import _clear_progress, _storm, _wipe_zz
from tests.test_parent_courses import _drop_parents, _parent

client = TestClient(app)


def test_brief_notes_priority_and_adapter() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    db = SessionLocal()
    try:
        edu = db.get(StudentEducationalState, storm.id)
        if edu is not None:
            edu.learner_memory = []
            db.commit()
    finally:
        db.close()
    course_id, node_id = _ready("zz-memory")
    parent_id = _parent()
    try:
        db = SessionLocal()
        try:
            student = db.get(Student, storm.id)
            goal = db.get(KcGoal, UUID(course_id))
            node = db.get(KcNode, UUID(node_id))
            brief = learner_brief(db, student, goal, node)
            assert brief.count("\n") <= 7
            assert not any(char.isdigit() for char in brief)
            edu = db.get(StudentEducationalState, storm.id)
            if edu is None:
                edu = StudentEducationalState(student_id=storm.id, learner_memory=[])
                db.add(edu)
            from app.models import LearnerCourseState

            course = LearnerCourseState(
                student_id=storm.id,
                goal_id=goal.id,
                course_summary={
                    "notes": [
                        {
                            "id": "n1",
                            "kind": "interest",
                            "text": "Likes dogs",
                            "source": "tutor",
                            "sessions": ["s1"],
                            "seen_at": "2026-12-20T00:00:00+00:00",
                        }
                    ]
                },
            )
            db.add(course)
            db.commit()
            promote_notes(db, student, goal)
            db.commit()
            db.refresh(edu)
            assert not any(item.get("text") == "Likes dogs" for item in (edu.learner_memory or []))
            course.course_summary = {
                "notes": [
                    {
                        "id": "n1",
                        "kind": "interest",
                        "text": "Likes dogs",
                        "source": "tutor",
                        "sessions": ["s1", "s2"],
                        "seen_at": "2026-12-20T00:00:00+00:00",
                    }
                ]
            }
            db.commit()
            promote_notes(db, student, goal)
            db.commit()
            db.refresh(edu)
            assert any(item.get("text") == "Likes dogs" for item in edu.learner_memory)
            course.course_summary = {
                "notes": [
                    {
                        "id": "n2",
                        "kind": "interest",
                        "text": "Said it",
                        "source": "child",
                        "sessions": ["s3"],
                        "seen_at": "2026-12-20T00:00:00+00:00",
                    }
                ]
            }
            db.commit()
            promote_notes(db, student, goal)
            db.commit()
            db.refresh(edu)
            assert any(item.get("text") == "Said it" for item in edu.learner_memory)
            edu.learner_memory = [
                {"id": f"n{i}", "kind": "interest", "text": f"Note {i}", "source": "tutor", "last_seen": "2026-12-20T00:00:00+00:00"}
                for i in range(25)
            ]
            db.commit()
            promote_notes(db, student, goal)
            db.commit()
            db.refresh(edu)
            assert len(edu.learner_memory) <= 20
            spec = judge_spec(node)
            adapted = adapt_goals_session(
                evidence=[
                    {
                        "item_id": "g1",
                        "kind": "check",
                        "status": "counted",
                        "with_help": False,
                        "quote": "The conditioned stimulus",
                        "message_seq": 2,
                    },
                    {
                        "item_id": "g2",
                        "kind": "own_words",
                        "status": "counted",
                        "with_help": False,
                        "quote": "paired with food",
                        "message_seq": 4,
                    },
                ],
                messages=[
                    {"role": "user", "content": "The conditioned stimulus", "seq": 2, "step": 0},
                    {"role": "user", "content": "The bell is paired with food until it causes the response.", "seq": 4, "step": 0},
                ],
            )
            analysis = analyze_component_close(
                mastery_spec=spec,
                blocks=adapted["blocks"],
                block_results=adapted["block_results"],
                messages=adapted["messages"],
                component_verdict="known",
            )
            assert analysis.actionable is True
        finally:
            db.close()

        listed = client.get(f"/kc/students/{storm.id}/learner-notes")
        assert listed.status_code == 200, listed.text
        note_id = listed.json()["notes"][0]["id"]
        deleted = client.delete(f"/kc/students/{storm.id}/learner-notes/{note_id}")
        assert deleted.status_code == 200, deleted.text
        assert deleted.json()["deleted"] is True

        db = SessionLocal()
        try:
            before = dict(db.get(Student, storm.id).child_profile or {})
        finally:
            db.close()
        listed = client.get(f"/kc/students/{storm.id}/learner-notes")
        suggestion = listed.json()["suggestions"]
        assert suggestion
        accepted = client.post(
            f"/kc/students/{storm.id}/learner-notes/suggestions/{suggestion[0]['id']}",
            json={"action": "accept"},
        )
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["field"] == "interests"
        db = SessionLocal()
        try:
            after = dict(db.get(Student, storm.id).child_profile or {})
        finally:
            db.close()
        assert after == before

        linked = client.put(f"/parents/{parent_id}/students", json={"student_ids": [str(storm.id)]})
        assert linked.status_code == 200, linked.text
        refused = client.put(
            f"/parents/{parent_id}/children/{storm.id}/courses/{course_id}/goal-priority",
            json={"kc_id": node_id, "item_id": "g1", "priority": "stretch"},
        )
        # g2 and g3 stay must-have, so this one change is allowed. Removing every must-have is not.
        assert refused.status_code == 200, refused.text
        for item_id in ("g2", "g3"):
            changed = client.put(
                f"/parents/{parent_id}/children/{storm.id}/courses/{course_id}/goal-priority",
                json={"kc_id": node_id, "item_id": item_id, "priority": "stretch"},
            )
            if item_id == "g3":
                assert changed.status_code == 422
            else:
                assert changed.status_code == 200, changed.text
    finally:
        _drop_parents()
        _wipe_zz()


def test_test_child_writes_no_memory() -> None:
    _wipe_zz()
    storm = _storm()
    db = SessionLocal()
    try:
        row = db.get(Student, storm.id)
        row.is_test = True
        db.commit()
        goal_course, node_id = None, None
    finally:
        db.close()
    course_id, node_id = _ready("zz-memory-test")
    try:
        db = SessionLocal()
        try:
            student = db.get(Student, storm.id)
            goal = db.get(KcGoal, UUID(course_id))
            node = db.get(KcNode, UUID(node_id))
            assert learner_brief(db, student, goal, node) == ""
            promote_notes(db, student, goal)
            edu = db.get(StudentEducationalState, storm.id)
            assert edu is None or not any(item.get("text") == "Test child note" for item in (edu.learner_memory or []))
        finally:
            db.close()
    finally:
        db = SessionLocal()
        try:
            row = db.get(Student, storm.id)
            row.is_test = False
            db.commit()
        finally:
            db.close()
        _wipe_zz()


def _wipe_memory(student_id) -> None:
    db = SessionLocal()
    try:
        edu = db.get(StudentEducationalState, student_id)
        if edu is not None:
            edu.learner_memory = []
            db.commit()
    finally:
        db.close()


def _remember(prompt: str) -> str:
    after_turn = prompt.split("\n\nThis turn\n", 1)[1]
    return after_turn.split("What you remember:\n", 1)[1].split("\n\n", 1)[0]


def test_strengthen_fade_clear_and_prompt_memory() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    _wipe_memory(storm.id)
    course_id, node_id = _ready("zz-memory-live")
    try:
        db = SessionLocal()
        try:
            edu = db.get(StudentEducationalState, storm.id)
            if edu is None:
                edu = StudentEducationalState(student_id=storm.id, learner_memory=[])
                db.add(edu)
            edu.learner_memory = [
                {
                    "id": "lt1",
                    "kind": "interest",
                    "text": "Likes weather maps",
                    "source": "child",
                    "strength": 3,
                    "status": "active",
                    "last_reinforced": "2026-12-20T00:00:00+00:00",
                    "sessions": ["old-a", "old-b"],
                }
            ]
            db.commit()
        finally:
            db.close()

        items, action = upsert_item([], {"kind": "interest", "text": "Likes dogs", "source": "child", "strength": 2, "status": "active"})
        assert action == "new"
        items, action = upsert_item(items, {"kind": "interest", "text": "Likes dogs", "source": "child"})
        assert action == "strengthened"
        assert items[0]["strength"] == 3
        faded = fade_long_term(
            [
                {
                    "id": "old",
                    "kind": "interest",
                    "text": "Old hobby",
                    "source": "tutor",
                    "strength": 2,
                    "status": "active",
                    "last_reinforced": "2026-01-01T00:00:00+00:00",
                }
            ]
        )
        assert faded == []

        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        opening = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert opening.status_code == 200, opening.text
        prompt = opening.json()["system_prompt"]
        remember = _remember(prompt)
        assert "Interest: Likes weather maps" in remember
        assert "strength" not in remember
        assert not any(char.isdigit() for char in remember)

        noted = client.post(
            f"/kc/tutor/sessions/{session_id}/tester-notes",
            json={"note": "Tester secret feedback about the child", "suggestion": "Do not show this"},
        )
        assert noted.status_code == 200, noted.text

        _turn(session_id, "I like dogs and I want to learn why bells matter.", "mem-1")
        _decide(
            session_id,
            "mem-1",
            "Dogs can learn a signal too.",
            {
                "reply": "Dogs can learn a signal too.",
                "seen": {
                    "profile_signals": [
                        {"kind": "interest", "text": "Likes dogs", "quote": "I like dogs"},
                        {"kind": "wants_to_learn", "text": "Wants to learn why bells matter", "quote": "why bells matter"},
                    ]
                },
            },
        )
        _turn(session_id, "I still like dogs a lot.", "mem-2")
        _decide(
            session_id,
            "mem-2",
            "We can use a dog example.",
            {
                "reply": "We can use a dog example.",
                "seen": {"profile_signals": [{"kind": "interest", "text": "Likes dogs", "quote": "I still like dogs"}]},
            },
        )
        later = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        remember_later = _remember(later)
        assert "Interest: Likes dogs" in remember_later
        assert "Wants to learn: Wants to learn why bells matter" in remember_later
        assert "Tester secret feedback" not in later
        assert "Do not show this" not in later

        db = SessionLocal()
        try:
            session = db.get(KcSession, UUID(session_id))
            interests = [
                item
                for item in (session.learner_model or {}).get("items") or []
                if item.get("kind") == "interest" and item.get("text") == "Likes dogs"
            ]
            assert len(interests) == 1
            assert int(interests[0]["strength"]) >= 3
            assert interests[0]["source"] == "child"
        finally:
            db.close()

        _turn(session_id, "Quiz me on the bell please.", "mem-3")
        decided = _decide(
            session_id,
            "mem-3",
            "Here is a quick check.",
            {"reply": "Here is a quick check.", "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus")},
        )
        check = decided["items"]["open_check"]
        wrong = 1 if check["options"][0] == "The conditioned stimulus" else 0
        _turn(session_id, check["options"][wrong], "mem-4", check_id=check["id"], choice_index=wrong, sureness="certain")
        _decide(session_id, "mem-4", "That pick was not right.", {"reply": "That pick was not right.", "seen": {}})
        _turn(session_id, "Quiz me on the bell again please.", "mem-5")
        decided = _decide(
            session_id,
            "mem-5",
            "Here is another quick check.",
            {"reply": "Here is another quick check.", "quick_check": _check("g1", "recall", "After the pairing, what is the bell called?", "The conditioned stimulus")},
        )
        check = decided["items"]["open_check"]
        wrong = 1 if check["options"][0] == "The conditioned stimulus" else 0
        missed = _turn(session_id, check["options"][wrong], "mem-6", check_id=check["id"], choice_index=wrong, sureness="guessing")
        assert "Stuck on:" in _remember(missed["system_prompt"])
        _decide(session_id, "mem-6", "Let us look at the bell another way.", {"reply": "Let us look at the bell another way.", "seen": {}})

        helped_words = "The food makes the dog drool with no learning, and the bell is the conditioned stimulus after it is paired with the food."
        _turn(session_id, helped_words, "mem-7")
        helped = _decide(
            session_id,
            "mem-7",
            "That explanation counted with the hint.",
            {
                "reply": "That explanation counted with the hint.",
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
        assert helped["messages"][-1]["role"] == "assistant"
        still_stuck = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        assert "Stuck on:" in _remember(still_stuck)

        own = "The food is the unconditioned stimulus because it causes watering with no learning, and the bell becomes the conditioned stimulus after pairing until the watering happens to the bell alone."
        _turn(session_id, own, "mem-9")
        cleared = _decide(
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
        assert cleared["messages"][-1]["role"] == "assistant"
        after = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        assert "Stuck on:" not in _remember(after)

        variables = client.get("/kc/tutor/variables", params={"session_id": session_id})
        assert variables.status_code == 200, variables.text
        rows = {row["name"]: row for row in variables.json()["variables"] if row.get("layer") == "Memory"}
        assert "What you remember" in rows
        assert "Stuck areas" in rows
        assert "cleared" in rows["Stuck areas"]["value"]
        assert any(name.startswith("Turn ") for name in rows)
        assert "Tester secret feedback" not in json.dumps(variables.json())
    finally:
        _wipe_memory(storm.id)
        _wipe_zz()
