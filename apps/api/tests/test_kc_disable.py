"""Disable takes a ready course off the child list. Delete still needs the password."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.database import SessionLocal
from app.main import app
from app.models import Parent
from app.studio import DELETE_PASSWORD
from tests.goals_helpers import _wipe_zz, ready_one_lesson

client = TestClient(app)


def _tutor_ids() -> set[str]:
    listed = client.get("/kc/tutor/courses")
    assert listed.status_code == 200, listed.text
    return {row["id"] for row in listed.json()}


def _library_ids(parent_id: str) -> set[str]:
    listed = client.get(f"/parents/{parent_id}/library")
    assert listed.status_code == 200, listed.text
    body = listed.json()
    rows = body["courses"] if isinstance(body, dict) and "courses" in body else body
    return {row["id"] for row in rows}


def _drop_parent(parent_id: str) -> None:
    db = SessionLocal()
    try:
        db.execute(delete(Parent).where(Parent.id == uuid.UUID(parent_id)))
        db.commit()
    finally:
        db.close()


def test_disable_keeps_the_course_and_hides_it_from_children_and_parents() -> None:
    _wipe_zz()
    parent = client.post("/parents", json={"name": f"ZZ Disable Parent {uuid.uuid4().hex[:6]}"})
    assert parent.status_code == 200, parent.text
    parent_id = parent.json()["id"]
    course_id = ""
    try:
        course_id, node_id = ready_one_lesson(code="zz-disable", title="ZZ disable ice")
        ready = client.get(f"/kc/courses/{course_id}")
        assert ready.status_code == 200, ready.text
        published_at = ready.json()["published_at"]
        assert ready.json()["ready"] is True
        assert published_at
        assert course_id in _tutor_ids()
        assert course_id in _library_ids(parent_id)

        disabled = client.post(f"/kc/courses/{course_id}/disable")
        assert disabled.status_code == 200, disabled.text
        body = disabled.json()
        assert body["ready"] is False
        assert body["published_at"] == published_at
        assert any(item["id"] == node_id for item in body["components"])

        kept = client.get(f"/kc/courses/{course_id}")
        assert kept.status_code == 200, kept.text
        assert kept.json()["ready"] is False
        assert kept.json()["published_at"] == published_at
        assert kept.json()["components"][0]["id"] == node_id
        assert course_id not in _tutor_ids()
        assert course_id not in _library_ids(parent_id)

        again = client.post(f"/kc/courses/{course_id}/ready")
        assert again.status_code == 200, again.text
        assert again.json()["ready"] is True
        assert again.json()["published_at"] == published_at
        assert course_id in _tutor_ids()
        assert course_id in _library_ids(parent_id)
    finally:
        if course_id:
            client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})
        _drop_parent(parent_id)
        _wipe_zz()


def test_disable_on_a_draft_leaves_published_at_empty() -> None:
    _wipe_zz()
    created = client.post(
        "/kc/courses",
        json={"code": "zz-disable-draft", "title": "ZZ disable draft", "audience": "12-14", "kind": "mastery"},
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    try:
        assert created.json()["published_at"] is None
        disabled = client.post(f"/kc/courses/{course_id}/disable")
        assert disabled.status_code == 200, disabled.text
        assert disabled.json()["ready"] is False
        assert disabled.json()["published_at"] is None
    finally:
        client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})
        _wipe_zz()


def test_saving_a_lesson_on_a_published_course_keeps_published_at() -> None:
    _wipe_zz()
    course_id = ""
    try:
        course_id, node_id = ready_one_lesson(code="zz-disable-edit", title="ZZ disable edit")
        ready = client.get(f"/kc/courses/{course_id}")
        assert ready.status_code == 200, ready.text
        published_at = ready.json()["published_at"]
        assert ready.json()["ready"] is True
        assert published_at
        detail = client.get(f"/kc/nodes/{node_id}")
        assert detail.status_code == 200, detail.text
        spec = dict(detail.json()["learning_spec"])
        spec["big_question"] = "Why does ice melt faster in warm water?"
        saved = client.put(f"/kc/nodes/{node_id}/learning-spec", json={"learning_spec": spec})
        assert saved.status_code == 200, saved.text
        kept = client.get(f"/kc/courses/{course_id}")
        assert kept.status_code == 200, kept.text
        assert kept.json()["ready"] is False
        assert kept.json()["published_at"] == published_at
    finally:
        if course_id:
            client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})
        _wipe_zz()


def test_delete_still_needs_the_password() -> None:
    _wipe_zz()
    created = client.post(
        "/kc/courses",
        json={"code": "zz-disable-delete", "title": "ZZ disable delete", "audience": "12-14", "kind": "mastery"},
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    try:
        wrong = client.post(f"/kc/courses/{course_id}/delete", json={"password": "not-it"})
        assert wrong.status_code == 422
        kept = client.get(f"/kc/courses/{course_id}")
        assert kept.status_code == 200, kept.text
        right = client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})
        assert right.status_code == 200, right.text
        gone = client.get(f"/kc/courses/{course_id}")
        assert gone.status_code == 404
    finally:
        client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})
        _wipe_zz()
