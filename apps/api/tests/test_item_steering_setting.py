"""The per-course steering setting stays off parent payloads."""

from fastapi.testclient import TestClient

from app.main import app
from tests.test_kc import _wipe_zz
from tests.test_parent_courses import _draft, _drop_courses, _drop_parents, _parent
from tests.blocks_course import make_blocks_course

client = TestClient(app)


def test_steering_route_and_the_default_on_a_new_course() -> None:
    _wipe_zz()
    created = client.post(
        "/kc/courses",
        json={"code": "zz-steer", "title": "ZZ steer", "audience": "12-14", "kind": "mastery", "lesson_format": "items"},
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    blocks = make_blocks_course(code="zz-steer-blocks", title="ZZ steer blocks", audience="12-14", kind="mastery")
    assert blocks.status_code == 200, blocks.text
    try:
        assert created.json()["steering_mode"] == "tutor_proposes"
        saved = client.put(f"/kc/courses/{course_id}/steering", json={"steering_mode": "tutor_proposes"})
        assert saved.status_code == 200, saved.text
        assert saved.json()["steering_mode"] == "tutor_proposes"
        assert client.put(f"/kc/courses/{course_id}/steering", json={"steering_mode": "free_chat_scored"}).status_code == 422
        assert client.put(f"/kc/courses/{course_id}/steering", json={"steering_mode": "other"}).status_code == 422
        converted = client.put(
            f"/kc/courses/{blocks.json()['id']}/steering", json={"steering_mode": "tutor_proposes"}
        )
        assert converted.status_code == 200, converted.text
        assert converted.json()["lesson_format"] == "items"
        assert converted.json()["steering_mode"] == "tutor_proposes"
    finally:
        _wipe_zz()


def test_parent_payloads_do_not_carry_the_steering_mode() -> None:
    parent_id = _parent()
    course_id = ""
    try:
        made = _draft(parent_id, "ZZ parent steer")
        course_id = made["id"]
        assert "steering_mode" not in made
        listed = client.get(f"/parents/{parent_id}/courses")
        assert listed.status_code == 200, listed.text
        assert all("steering_mode" not in row for row in listed.json())
        builder = client.get(f"/parents/{parent_id}/courses/{course_id}")
        assert builder.status_code == 200, builder.text
        assert "steering_mode" not in builder.json()
    finally:
        if course_id:
            _drop_courses(course_id)
        _drop_parents(parent_id)
