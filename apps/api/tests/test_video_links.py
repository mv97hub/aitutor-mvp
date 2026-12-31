"""Optional component video links: save, load, disable, publish, and the lesson payload."""

from fastapi.testclient import TestClient

from app.main import app
from app.studio import DELETE_PASSWORD
from app.video_links import clean_video_links
from tests.goals_helpers import _storm, _wipe_zz, ready_one_lesson, store_goals

client = TestClient(app)

YOUTUBE = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
VIMEO = "https://vimeo.com/123456"


def test_clean_video_links_accepts_http_and_rejects_unsafe_schemes() -> None:
    assert clean_video_links(None) == []
    assert clean_video_links([]) == []
    assert clean_video_links([YOUTUBE, "  ", YOUTUBE, VIMEO]) == [YOUTUBE, VIMEO]
    try:
        clean_video_links(["javascript:alert(1)"])
        raise AssertionError("javascript URLs must be rejected")
    except ValueError as exc:
        assert "http" in str(exc)
    try:
        clean_video_links(["data:text/html,hi"])
        raise AssertionError("data URLs must be rejected")
    except ValueError as exc:
        assert "http" in str(exc)


def test_video_links_save_load_disable_publish_and_lesson() -> None:
    _wipe_zz()
    course_id = ""
    try:
        course_id, node_id = ready_one_lesson(code="zz-video-links", title="ZZ video links")
        empty = client.get(f"/kc/courses/{course_id}")
        assert empty.status_code == 200, empty.text
        assert empty.json()["components"][0]["video_links"] == []

        saved = client.put(
            f"/kc/nodes/{node_id}/video-links",
            json={"video_links": [YOUTUBE, VIMEO]},
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["video_links"] == [YOUTUBE, VIMEO]
        loaded = client.get(f"/kc/nodes/{node_id}")
        assert loaded.status_code == 200, loaded.text
        assert loaded.json()["video_links"] == [YOUTUBE, VIMEO]
        course = client.get(f"/kc/courses/{course_id}")
        assert course.json()["ready"] is False
        assert course.json()["components"][0]["video_links"] == [YOUTUBE, VIMEO]

        spec = dict(loaded.json()["learning_spec"])
        kept_spec = client.put(f"/kc/nodes/{node_id}/learning-spec", json={"learning_spec": spec})
        assert kept_spec.status_code == 200, kept_spec.text
        after_spec = client.get(f"/kc/nodes/{node_id}")
        assert after_spec.json()["video_links"] == [YOUTUBE, VIMEO]

        ready = client.post(f"/kc/courses/{course_id}/ready")
        assert ready.status_code == 200, ready.text
        assert ready.json()["ready"] is True
        assert ready.json()["published_at"]
        assert ready.json()["components"][0]["video_links"] == [YOUTUBE, VIMEO]

        storm = _storm()
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": str(storm.id), "course_id": course_id, "kc_id": node_id},
        )
        assert opened.status_code == 200, opened.text
        assert opened.json()["video_links"] == [YOUTUBE, VIMEO]
        session_id = opened.json()["id"]
        again = client.get(f"/kc/tutor/sessions/{session_id}")
        assert again.status_code == 200, again.text
        assert again.json()["video_links"] == [YOUTUBE, VIMEO]

        disabled = client.post(f"/kc/courses/{course_id}/disable")
        assert disabled.status_code == 200, disabled.text
        assert disabled.json()["ready"] is False
        assert disabled.json()["components"][0]["video_links"] == [YOUTUBE, VIMEO]
        enabled = client.post(f"/kc/courses/{course_id}/ready")
        assert enabled.status_code == 200, enabled.text
        assert enabled.json()["components"][0]["video_links"] == [YOUTUBE, VIMEO]

        cleared = client.put(f"/kc/nodes/{node_id}/video-links", json={"video_links": []})
        assert cleared.status_code == 200, cleared.text
        assert cleared.json()["video_links"] == []
        refused = client.put(
            f"/kc/nodes/{node_id}/video-links",
            json={"video_links": ["javascript:alert(1)"]},
        )
        assert refused.status_code == 422
        still = client.get(f"/kc/nodes/{node_id}")
        assert still.json()["video_links"] == []
    finally:
        if course_id:
            client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})
        _wipe_zz()


def test_saving_outcomes_does_not_drop_video_links() -> None:
    _wipe_zz()
    course_id = ""
    try:
        created = client.post(
            "/kc/courses",
            json={"code": "zz-video-keep", "title": "ZZ video keep", "audience": "12-14", "kind": "mastery"},
        )
        assert created.status_code == 200, created.text
        course_id = created.json()["id"]
        pushed = client.post(
            f"/kc/courses/{course_id}/push",
            json={"components": [{"code": "zz-video-keep-lesson", "title": "Keep links"}]},
        )
        assert pushed.status_code == 200, pushed.text
        node_id = pushed.json()["components"][0]["id"]
        store_goals(node_id)
        saved = client.put(f"/kc/nodes/{node_id}/video-links", json={"video_links": [YOUTUBE]})
        assert saved.status_code == 200, saved.text
        store_goals(node_id)
        loaded = client.get(f"/kc/nodes/{node_id}")
        assert loaded.json()["video_links"] == [YOUTUBE]
    finally:
        if course_id:
            client.post(f"/kc/courses/{course_id}/delete", json={"password": DELETE_PASSWORD})
        _wipe_zz()
