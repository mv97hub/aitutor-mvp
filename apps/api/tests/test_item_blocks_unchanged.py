"""A converted goals session keeps a stable payload and prompt."""

from fastapi.testclient import TestClient

from app.main import app
from tests.test_kc import _clear_progress, _make, _node, _ready, _spec, _store_goals, _storm, _wipe_zz

client = TestClient(app)


def test_block_session_payload_and_prompt_match_the_baseline() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course = _ready(_make("zz-baseline", title="Baseline course"), [_spec("zz-baseline-fact", "Angle sum")])
    factual = _node(course, "zz-baseline-fact")
    try:
        _store_goals(factual["id"])
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": str(storm.id), "course_id": course["id"], "kc_id": factual["id"]},
        )
        assert opened.status_code == 200, opened.text
        body = opened.json()
        assert body["recipe"] == "item_walk"
        assert body["step_label"] == ""
        assert "items" in body
        assert body["items"]["big_question"]
        prompt = client.get(f"/kc/tutor/sessions/{body['id']}/prompt")
        assert prompt.status_code == 200, prompt.text
        text = prompt.json()["system_prompt"]
        assert prompt.json()["recipe"] == "item_walk"
        assert "How can a sound make a dog's mouth water?" in text
        assert "Block 1 of 1: Topic / Goal" not in text
    finally:
        _wipe_zz()
