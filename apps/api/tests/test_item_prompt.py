"""Tutor prompt for a goals lesson."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.item_prompt import tutor_response_schema
from app.main import app
from tests.test_item_creator import FIXTURE, OUTCOMES, _push, with_depth_lines
from tests.test_kc import _clear_progress, _storm, _wipe_zz

client = TestClient(app)


def _strict(schema: object) -> None:
    if not isinstance(schema, dict):
        return
    if schema.get("type") == "object":
        assert schema.get("additionalProperties") is False
        properties = schema.get("properties") or {}
        assert set(schema.get("required") or []) == set(properties)
        for child in properties.values():
            _strict(child)
    if schema.get("type") == "array":
        _strict(schema.get("items"))
    assert "maxItems" not in schema


def _ready_goals() -> tuple[dict, str]:
    created = client.post(
        "/kc/courses",
        json={"code": "zz-item-prompt", "title": "ZZ item prompt", "audience": "12-14", "kind": "mastery", "lesson_format": "items"},
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    assert client.put(f"/kc/courses/{course_id}/outcomes", json={"outcomes": OUTCOMES}).status_code == 200
    node_id = _push(course_id, "zz-item-prompt-1", "Classical conditioning")
    spec = json.loads(FIXTURE.read_text())
    spec["key_items"] = [
        "Unconditioned stimulus and response",
        "Conditioned stimulus and response",
        "Pairing a signal with the unconditioned stimulus",
    ]
    spec = with_depth_lines(spec)
    stored = client.post(f"/kc/nodes/{node_id}/lesson", json={"result": spec})
    assert stored.status_code == 200, stored.text
    ready = client.post(f"/kc/courses/{course_id}/ready")
    assert ready.status_code == 200, ready.text
    return created.json(), node_id


def test_prompt_cache_prefix_schema_and_forbidden_words() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course, node_id = _ready_goals()
    try:
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": str(storm.id), "course_id": course["id"], "kc_id": node_id},
        )
        assert opened.status_code == 200, opened.text
        session_id = opened.json()["id"]
        assert client.post(f"/kc/tutor/sessions/{session_id}/speech", json={"content": "Hello. What do you already think?"}).status_code == 200
        first = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "I think the bell makes the dog hungry.", "turn_id": "t1", "revision": client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"]},
        )
        assert first.status_code == 200, first.text
        decided = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={
                "reply": "The bell starts as a signal that meant nothing.",
                "decision": "stay",
                "turn_id": "t1",
                "item_decision": {"reply": "The bell starts as a signal that meant nothing.", "seen": {}, "move": "explanation", "item_ids": ["g2"]},
            },
        )
        assert decided.status_code == 200, decided.text
        second = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "The food makes the dog salivate before any learning.", "turn_id": "t2", "revision": decided.json()["revision"]},
        )
        assert second.status_code == 200, second.text
        before = "This turn"
        assert first.json()["system_prompt"].split(before)[0] == second.json()["system_prompt"].split(before)[0]
        assert first.json()["response_schema"] == second.json()["response_schema"]
        schema = first.json()["response_schema"]
        assert list(schema["properties"])[0] == "seen"
        _strict(schema)
        prompt = first.json()["system_prompt"]
        assert "Never say item, block, substep, rubric or scorer." in prompt
        assert "Never say an outcome is met" in prompt
        assert "The app draws the picture." in prompt
        assert "kind timeline" in prompt
        assert "kind bars" in prompt
        assert "kind ppc" in prompt
        assert "kind market" in prompt
        assert "kind adas" in prompt
        assert "diagram" in schema["properties"]
        kinds = {
            branch["properties"]["kind"]["enum"][0]
            for branch in schema["properties"]["diagram"]["anyOf"]
            if isinstance(branch, dict) and branch.get("type") == "object"
        }
        assert kinds == {"boxes", "compare", "timeline", "bars", "ppc", "market", "adas"}
        assert "seen" in tutor_response_schema(json.loads(Path(FIXTURE).read_text()))["properties"]
    finally:
        _wipe_zz()


def _teach(prompt: str) -> str:
    return prompt.split("\n\nWhat to teach\n", 1)[1].split("\n\nThis turn\n", 1)[0]


def test_opening_prompt_lists_outcomes_and_key_items() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course, node_id = _ready_goals()
    try:
        opened = client.post(
            "/kc/tutor/sessions",
            json={"student_id": str(storm.id), "course_id": course["id"], "kc_id": node_id},
        )
        assert opened.status_code == 200, opened.text
        session_id = opened.json()["id"]
        prompt = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert prompt.status_code == 200, prompt.text
        text = prompt.json()["system_prompt"]
        teach = _teach(text)
        spec = json.loads(FIXTURE.read_text())
        assert "Name the four parts of classical conditioning in an example." in teach
        assert "Explain how a signal that meant nothing comes to cause a response." in teach
        assert "Predict what happens when the signal keeps coming but the real thing never follows." in teach
        assert "Key item: Unconditioned stimulus and response" in teach
        assert "Key item: Conditioned stimulus and response" in teach
        assert "Finish depth: Deeper" in teach
        assert "Basic:" in teach
        assert "Deeper:" in teach
        assert "Expert:" in teach
        assert "Statement:" not in teach
        assert "Target:" not in teach
        assert "Course outcomes" not in text
        assert spec["items"][0]["statement"] not in teach
        assert "name the component" in text
        assert "what success looks like here" in text
        assert "stop at the high-level picture or keep going" in text
        assert "say so in plain words" in text
        assert "Expert is reachable" in text
        assert "Recall can support Basic" in text
        assert "Deeper and Expert need understanding" in text
        assert "broader than the one before" in text
        assert "own words about that layer" not in text
        assert "ask how they want to start" in text
        this_turn = text.split("\n\nThis turn\n", 1)[1].split("\n\nWhat just happened\n", 1)[0]
        assert "Depth shown so far: Not yet" in this_turn
        assert "Finish depth for this component: Deeper" in this_turn
        assert "at most four" in text
        assert "Never say an outcome is met" in text
        assert prompt.json()["user_message"] == "Open the lesson."
        spoken = client.post(
            f"/kc/tutor/sessions/{session_id}/speech",
            json={"content": "Hello. What do you already think?"},
        )
        assert spoken.status_code == 200, spoken.text
        asked = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "Quiz me on the parts.",
                "turn_id": "p1",
                "revision": client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"],
                "intent": "check",
                "item_id": "g1",
            },
        )
        assert asked.status_code == 200, asked.text
        opened_check = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={
                "reply": "Here is a quick check.",
                "decision": "stay",
                "turn_id": "p1",
                "item_decision": {
                    "reply": "Here is a quick check.",
                    "quick_check": {
                        "present": True,
                        "item_ids": ["g1"],
                        "purpose": "recall",
                        "depth": "basic",
                        "question": "After training, what is the bell?",
                        "options": ["The conditioned stimulus", "Something else entirely", "A third option here"],
                        "answer_text": "The conditioned stimulus",
                        "why": "This option matches the lesson.",
                        "correct_index": 0,
                    },
                },
            },
        )
        assert opened_check.status_code == 200, opened_check.text
        check = opened_check.json()["items"]["open_check"]
        picked = check["options"].index("The conditioned stimulus")
        marked = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "The conditioned stimulus",
                "turn_id": "p2",
                "revision": opened_check.json()["revision"],
                "check_id": check["id"],
                "choice_index": picked,
                "sureness": "pretty_sure",
            },
        )
        assert marked.status_code == 200, marked.text
        assert "A depth just changed" in marked.json()["system_prompt"]
        saved = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={
                "reply": "That check is marked.",
                "decision": "stay",
                "turn_id": "p2",
                "item_decision": {"reply": "That check is marked.", "seen": {}},
            },
        )
        assert saved.status_code == 200, saved.text
        later = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "What should I try next?",
                "turn_id": "p3",
                "revision": saved.json()["revision"],
            },
        )
        assert later.status_code == 200, later.text
        later_prompt = later.json()["system_prompt"]
        assert "A depth just changed" not in later_prompt
        assert "Do not offer another check" in later_prompt
        assert "Next layer to teach" in later_prompt
    finally:
        _wipe_zz()
