"""A block session keeps the payload and prompt captured before the goals loop."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from tests.test_kc import _clear_progress, _make, _node, _ready, _spec, _storm, _wipe_zz

client = TestClient(app)
BASELINE = json.loads((Path(__file__).resolve().parent / "fixtures" / "block_session_baseline.json").read_text())


def test_block_session_payload_and_prompt_match_the_baseline() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    original = client.get("/tutor-profile")
    assert original.status_code == 200, original.text
    restored = client.put("/tutor-profile", json=BASELINE["tutor_profile"])
    assert restored.status_code == 200, restored.text
    course = _ready(_make("zz-baseline", title="Baseline course"), [_spec("zz-baseline-fact", "Angle sum")])
    factual = _node(course, "zz-baseline-fact")
    try:
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": str(storm.id), "course_id": course["id"], "kc_id": factual["id"]},
        )
        assert opened.status_code == 200, opened.text
        assert sorted(opened.json().keys()) == BASELINE["session_keys"]
        prompt = client.get(f"/kc/tutor/sessions/{opened.json()['id']}/prompt")
        assert prompt.status_code == 200, prompt.text
        assert prompt.json()["system_prompt"] == BASELINE["system_prompt"]
    finally:
        client.put("/tutor-profile", json=original.json())
        _wipe_zz()
