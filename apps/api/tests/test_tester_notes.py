"""Tester notes land on the lesson they were written in, and stay out of the parent chat."""

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError

from app.database import SessionLocal, engine
from app.main import app
from app.models import KcMessage, KcSession, Student
from app.seed import seed
from app.studio import DELETE_PASSWORD

client = TestClient(app)


def _database_ready() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except OperationalError:
        return False


def test_the_tester_note_migration_keeps_the_note_off_the_transcript() -> None:
    revision = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "058_kc_tester_notes.py"
    text_body = revision.read_text()
    upgrade = text_body.split("def upgrade")[1].split("def downgrade")[0]
    assert 'op.create_table(\n        "kc_tester_notes"' in upgrade
    for name in (
        "session_id",
        "anchor_message_id",
        "anchor_seq",
        "student_id",
        "display_name",
        "goal_id",
        "kc_id",
        "step_label",
        "active_block_type",
        "active_substep_label",
        "reply_in_flight",
        "note",
        "suggestion",
        "tutor_profile_id",
        "tutor_model",
    ):
        assert f'"{name}"' in upgrade
    assert 'ondelete="CASCADE"' in upgrade
    assert '["anchor_message_id"], ["kc_messages.id"], ondelete="SET NULL"' in upgrade
    assert "char_length(note) >= 1 AND char_length(note) <= 2000" in upgrade
    assert "char_length(suggestion) <= 2000" in upgrade
    assert "kc_messages" not in upgrade.split("anchor_message_id")[0]
    assert "drop_table" not in upgrade


def _student(name: str) -> str:
    created = client.post("/students", json={"display_name": name, "age": 10})
    assert created.status_code == 200, created.text
    return created.json()["id"]


def _open_session(student_id: str, code: str) -> tuple[str, str, str]:
    created = client.post(
        "/kc/courses",
        json={
            "code": code,
            "title": "ZZ feedback course",
            "description": "Tester notes.",
            "audience": "9-11",
            "kind": "mastery",
            "minutes": None,
        },
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    pushed = client.post(
        f"/kc/courses/{course_id}/push",
        json={"components": [{"code": f"{code}-fact", "title": "Feedback fact"}]},
    )
    assert pushed.status_code == 200, pushed.text
    node_id = pushed.json()["components"][0]["id"]
    saved = client.put(
        f"/kc/nodes/{node_id}",
        json={
            "title": "Feedback fact",
            "outline": "How the fact works.",
            "core_truth": "The river is blue.",
            "rubric": ["Names the color."],
            "misconceptions": [],
            "prerequisite_codes": [],
            "encompasses_codes": [],
            "blocks": [
                {
                    "id": "blk-1",
                    "type": "topic_goal",
                    "data": {"topic": "Feedback fact", "goal": "Explain the color."},
                }
            ],
        },
    )
    assert saved.status_code == 200, saved.text
    assert client.post(f"/kc/courses/{course_id}/ready").status_code == 200
    opened = client.post(
        "/kc/tutor/sessions",
        json={"student_id": student_id, "course_id": course_id, "kc_id": node_id},
    )
    assert opened.status_code == 200, opened.text
    return opened.json()["id"], course_id, node_id


def _drop(code: str) -> None:
    for item in client.get("/kc/courses").json():
        if item["code"] == code:
            client.post(f"/kc/courses/{item['id']}/delete", json={"password": DELETE_PASSWORD})


def test_a_note_anchors_to_the_lesson_without_calling_the_tutor() -> None:
    if not _database_ready():
        pytest.skip("Postgres is not available")
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()

    code = f"zz-note-{uuid.uuid4().hex[:8]}"
    student_id = _student(f"ZZ Note {uuid.uuid4().hex[:6]}")
    test_id = _student(f"ZZ Test Note {uuid.uuid4().hex[:6]}")
    parent = client.post("/parents", json={"name": f"ZZ Note Parent {uuid.uuid4().hex[:6]}"})
    assert parent.status_code == 200, parent.text
    parent_id = parent.json()["id"]
    session_id = ""
    try:
        marked = SessionLocal()
        try:
            row = marked.get(Student, uuid.UUID(test_id))
            assert row is not None
            row.is_test = True
            marked.commit()
            child_name = marked.get(Student, uuid.UUID(student_id)).display_name
        finally:
            marked.close()

        session_id, course_id, _node_id = _open_session(student_id, code)
        test_session, _test_course, _test_node = _open_session(test_id, f"{code}-test")

        empty = client.post(
            f"/kc/tutor/sessions/{session_id}/tester-notes",
            json={"note": "  Nothing has been said yet.  ", "reply_in_flight": True},
        )
        assert empty.status_code == 200, empty.text
        first = empty.json()
        assert first["note"] == "Nothing has been said yet."
        assert first["suggestion"] == ""
        assert first["anchor_message_id"] is None
        assert first["anchor_seq"] is None
        assert first["reply_in_flight"] is True
        assert first["display_name"] == child_name
        assert first["student_id"] == student_id
        assert first["goal_id"] == course_id
        assert first["session_id"] == session_id
        assert first["step_label"]
        assert "tutor_model" in first

        stored = SessionLocal()
        try:
            message = KcMessage(
                session_id=uuid.UUID(session_id),
                role="assistant",
                content="The river is blue.",
                seq=1,
                step=0,
            )
            other = KcMessage(
                session_id=uuid.UUID(test_session),
                role="assistant",
                content="Other lesson.",
                seq=1,
                step=0,
            )
            stored.add(message)
            stored.add(other)
            stored.commit()
            message_id = str(message.id)
            other_id = str(other.id)
            before = stored.scalar(select(KcMessage).where(KcMessage.session_id == uuid.UUID(session_id)))
            assert before is not None
        finally:
            stored.close()

        refused = client.post(
            f"/kc/tutor/sessions/{session_id}/tester-notes",
            json={"note": "Wrong chat.", "anchor_message_id": other_id},
        )
        assert refused.status_code == 400, refused.text

        anchored = client.post(
            f"/kc/tutor/sessions/{session_id}/tester-notes",
            json={
                "note": "The hint covered the answer.\nLook at the second line.",
                "suggestion": "Show the hint after a try.",
                "anchor_message_id": message_id,
                "reply_in_flight": False,
            },
        )
        assert anchored.status_code == 200, anchored.text
        second = anchored.json()
        assert second["anchor_message_id"] == message_id
        assert second["anchor_seq"] == 1
        assert second["suggestion"] == "Show the hint after a try."

        detail = client.get(f"/kc/sessions/{session_id}").json()
        assert [row["id"] for row in detail["messages"]] == [message_id]
        assert [row["id"] for row in detail["tester_notes"]] == [first["id"], second["id"]]

        assert client.post(
            f"/kc/tutor/sessions/{session_id}/tester-notes",
            json={"note": "   "},
        ).status_code == 422
        assert client.post(
            f"/kc/tutor/sessions/{session_id}/tester-notes",
            json={"note": "x" * 2001},
        ).status_code == 422

        finished = SessionLocal()
        try:
            chat = finished.get(KcSession, uuid.UUID(session_id))
            assert chat is not None
            chat.status = "completed"
            gone = finished.get(KcMessage, uuid.UUID(message_id))
            finished.delete(gone)
            finished.commit()
        finally:
            finished.close()

        after_finish = client.post(
            f"/kc/tutor/sessions/{session_id}/tester-notes",
            json={"note": "Still useful after the topic ends."},
        )
        assert after_finish.status_code == 200, after_finish.text
        kept = client.get(f"/kc/sessions/{session_id}").json()
        moved = next(row for row in kept["tester_notes"] if row["id"] == second["id"])
        assert moved["anchor_message_id"] is None
        assert moved["anchor_seq"] == 1

        hidden = client.post(
            f"/kc/tutor/sessions/{test_session}/tester-notes",
            json={"note": "From a test child."},
        )
        assert hidden.status_code == 200, hidden.text
        everyone = client.get("/kc/tester-notes", params={"include_test": True, "course_id": course_id})
        assert everyone.status_code == 200, everyone.text
        assert {row["id"] for row in everyone.json()} >= {first["id"], second["id"], after_finish.json()["id"]}
        real_only = client.get("/kc/tester-notes", params={"include_test": False, "student_id": test_id})
        assert real_only.status_code == 200, real_only.text
        assert real_only.json() == []
        named = client.get("/kc/tester-notes", params={"include_test": True, "student_id": student_id})
        assert all(row["display_name"] == child_name for row in named.json())

        client.put(f"/parents/{parent_id}/students", json={"student_ids": [student_id]})
        parent_chat = client.get(f"/parents/{parent_id}/children/{student_id}/sessions/{session_id}")
        assert parent_chat.status_code == 200, parent_chat.text
        assert "tester_notes" not in parent_chat.json()
        assert "prompts" not in parent_chat.json()
    finally:
        _drop(code)
        _drop(f"{code}-test")
