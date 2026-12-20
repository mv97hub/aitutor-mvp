"""Learner notes, goal priority, and the Graph-2 adapter. No model call."""

import json
from uuid import UUID

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.graph2.items_adapter import adapt_goals_session, judge_spec
from app.graph2.signals import analyze_component_close
from app.item_memory import learner_brief, promote_notes
from app.main import app
from app.models import KcGoal, KcNode, Student, StudentEducationalState
from tests.test_item_creator import FIXTURE
from tests.test_item_loop import _ready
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
            assert brief.count("\n") <= 5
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
