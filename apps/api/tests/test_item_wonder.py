"""Wonder Jar save, list, and explore. No model call."""

import json

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import LearnerCuriosityNode, Student
from tests.test_item_loop import _decide, _open, _ready, _speak, _turn
from tests.test_kc import _clear_progress, _storm, _wipe_zz

client = TestClient(app)


def test_save_list_explore_and_a_wonder_changes_no_goal() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-wonder")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        before = client.get(f"/kc/tutor/sessions/{session_id}").json()["items"]["goals"]
        _turn(session_id, "I wonder why dogs dream at night.", "w-1")
        decided = _decide(
            session_id,
            "w-1",
            "Dogs do dream. We can save that question.",
            {
                "reply": "Dogs do dream. We can save that question.",
                "move": "chat",
                "seen": {"wonder": "why dogs dream at night", "goals": []},
            },
        )
        assert decided["items"]["offered_wonder"]["text"] == "why dogs dream at night"
        assert any(button["intent"] == "save_wonder" for button in decided["items"]["buttons"])
        _turn(session_id, "Save it for later", "w-2", intent="save_wonder")
        listed = client.get(f"/kc/students/{storm.id}/courses/{course_id}/wonders")
        assert listed.status_code == 200, listed.text
        assert listed.json()[0]["text"] == "why dogs dream at night"
        wonder_id = listed.json()[0]["id"]
        explored = client.put(f"/kc/wonders/{wonder_id}", json={"status": "explored"})
        assert explored.status_code == 200, explored.text
        assert explored.json()["status"] == "explored"
        after = client.get(f"/kc/tutor/sessions/{session_id}").json()["items"]["goals"]
        assert after == before
    finally:
        _wipe_zz()


def test_a_wonder_missing_from_the_message_is_ignored_and_the_budget_hides_explore() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-wonder-budget")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "The bell means dinner.", "b-1")
        ignored = _decide(
            session_id,
            "b-1",
            "Let us stay with the bell.",
            {"reply": "Let us stay with the bell.", "seen": {"wonder": "why is the sky blue", "goals": []}},
        )
        assert not ignored["items"].get("offered_wonder")
        db = SessionLocal()
        try:
            from app.models import KcSession

            session = db.get(KcSession, session_id)
            state = dict(session.item_state or {})
            state["wonder_turns_used"] = 2
            session.item_state = state
            db.commit()
        finally:
            db.close()
        _turn(session_id, "I wonder why bells can stand for food.", "b-2")
        decided = _decide(
            session_id,
            "b-2",
            "That is a side question.",
            {"reply": "That is a side question.", "seen": {"wonder": "why bells can stand for food", "goals": []}},
        )
        intents = [button["intent"] for button in decided["items"]["buttons"]]
        assert "save_wonder" in intents
        assert "explore_wonder" not in intents
    finally:
        _wipe_zz()


def test_a_test_child_writes_no_wonder() -> None:
    _wipe_zz()
    storm = _storm()
    db = SessionLocal()
    try:
        row = db.get(Student, storm.id)
        row.is_test = True
        db.commit()
    finally:
        db.close()
    course_id, node_id = _ready("zz-wonder-test")
    try:
        session_id = _open(course_id, node_id)["id"]
        saved = client.post(
            f"/kc/tutor/sessions/{session_id}/wonders",
            json={"text": "Why do dogs dream?", "source": "child"},
        )
        assert saved.status_code == 200, saved.text
        db = SessionLocal()
        try:
            assert db.query(LearnerCuriosityNode).filter(LearnerCuriosityNode.student_id == storm.id).count() == 0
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
