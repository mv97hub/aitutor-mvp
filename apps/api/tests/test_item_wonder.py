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
        assert any(button["intent"] == "explore_wonder" for button in decided["items"]["buttons"])
        labels = [button["label"] for button in decided["items"]["buttons"]]
        assert labels[:3] == ["Explore it now", "Save it to my Wonder Jar", "Back to the lesson"]
        assert labels.count("Save it to my Wonder Jar") == 1
        assert "Save it for later" not in labels
        saved_turn = _turn(session_id, "Save it to my Wonder Jar", "w-2", intent="save_wonder")
        assert saved_turn["items"]["wonders"][0]["text"] == "why dogs dream at night"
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


def test_tutor_curiosity_moves_do_not_spend_the_explore_budget() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-wonder-curiosity")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        for index in (1, 2):
            _turn(session_id, f"Tell me a little more about the bell, turn {index}.", f"c-{index}")
            _decide(
                session_id,
                f"c-{index}",
                "The bell is a signal in this lesson.",
                {"reply": "The bell is a signal in this lesson.", "move": "curiosity", "seen": {"goals": []}},
            )
        _turn(session_id, "I wonder why dogs dream at night.", "c-3")
        decided = _decide(
            session_id,
            "c-3",
            "Dogs do dream. We can save that question.",
            {
                "reply": "Dogs do dream. We can save that question.",
                "move": "chat",
                "seen": {"wonder": "why dogs dream at night", "goals": []},
            },
        )
        intents = [button["intent"] for button in decided["items"]["buttons"]]
        assert "save_wonder" in intents
        assert "explore_wonder" in intents
        _turn(session_id, "Explore it now", "c-4", intent="explore_wonder")
        _decide(session_id, "c-4", "Let us look at that for a moment.", {"reply": "Let us look at that for a moment.", "seen": {}})
        _turn(session_id, "I wonder why cats purr.", "c-5")
        again = _decide(
            session_id,
            "c-5",
            "Cats purr when they are content.",
            {"reply": "Cats purr when they are content.", "move": "chat", "seen": {"wonder": "why cats purr", "goals": []}},
        )
        assert any(button["intent"] == "explore_wonder" for button in again["items"]["buttons"])
        _turn(session_id, "Explore it now", "c-6", intent="explore_wonder")
        _decide(session_id, "c-6", "A short look, then back.", {"reply": "A short look, then back.", "seen": {}})
        _turn(session_id, "I wonder why birds sing.", "c-7")
        spent = _decide(
            session_id,
            "c-7",
            "Birds sing to talk to each other.",
            {"reply": "Birds sing to talk to each other.", "move": "chat", "seen": {"wonder": "why birds sing", "goals": []}},
        )
        spent_intents = [button["intent"] for button in spent["items"]["buttons"]]
        spent_labels = [button["label"] for button in spent["items"]["buttons"]]
        assert "save_wonder" in spent_intents
        assert "explore_wonder" not in spent_intents
        assert "Save it to my Wonder Jar" in spent_labels
        assert "Back to the lesson" in spent_labels
        assert "Save it for later" not in spent_labels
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
        labels = [button["label"] for button in decided["items"]["buttons"]]
        assert "save_wonder" in intents
        assert "explore_wonder" not in intents
        assert labels[:2] == ["Save it to my Wonder Jar", "Back to the lesson"]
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


def test_placeholder_question_is_not_offered_or_listed() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-wonder-placeholder")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        refused = client.post(
            f"/kc/tutor/sessions/{session_id}/wonders",
            json={"text": "I have a question", "source": "child"},
        )
        assert refused.status_code == 422
        _turn(session_id, "The bell means dinner is coming soon.", "p-1")
        decided = _decide(
            session_id,
            "p-1",
            "What is your question?",
            {"reply": "What is your question?", "seen": {"wonder": "I have a question", "question_asked": True, "goals": []}},
        )
        assert not decided["items"].get("offered_wonder")
        assert all(button["intent"] != "save_wonder" for button in decided["items"]["buttons"])
        listed = client.get(f"/kc/tutor/sessions/{session_id}").json()["items"]["wonders"]
        assert listed == []
    finally:
        _wipe_zz()
