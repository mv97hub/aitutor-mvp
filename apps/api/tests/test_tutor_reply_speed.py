"""Usual lesson turns ask for a smaller tutor object."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.item_prompt import tutor_response_schema, tutor_turn_needs
from app.lesson_transcript import MAX_LINES, bound_lesson_messages
from app.main import app
from app.models import DEFAULT_TUTOR_MODEL
from tests.goals_helpers import _clear_progress, _storm, _wipe_zz
from tests.test_item_prompt import _ready_goals

client = TestClient(app)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "items_classical_conditioning.json"


def test_usual_turn_schema_omits_unused_extras_and_keeps_reply_first() -> None:
    spec = json.loads(FIXTURE.read_text())
    usual = tutor_response_schema(spec)
    assert list(usual["properties"])[0] == "reply"
    assert list(usual["required"])[0] == "reply"
    assert list(usual["properties"])[-1] == "seen"
    assert "quick_check" not in usual["properties"]
    assert "diagram" not in usual["properties"]
    assert "check_review" not in usual["properties"]
    assert "suggestions" in usual["properties"]
    needs = tutor_turn_needs()
    assert needs["quick_check"] is False
    assert needs["diagram"] is False
    assert needs["seen"] is True


def test_check_show_and_dispute_turns_ask_for_the_needed_fields() -> None:
    spec = json.loads(FIXTURE.read_text())
    check = tutor_response_schema(spec, intent="check")
    assert "quick_check" in check["properties"]
    assert "diagram" not in check["properties"]
    assert list(check["properties"])[0] == "reply"
    show = tutor_response_schema(spec, intent="show")
    assert "diagram" in show["properties"]
    assert "quick_check" not in show["properties"]
    disputed = tutor_response_schema(spec, disputed=True)
    assert "check_review" in disputed["properties"]
    assert "quick_check" in disputed["properties"]
    opening = tutor_response_schema(spec, opening=True)
    assert "quick_check" not in opening["properties"]
    assert "diagram" not in opening["properties"]
    held = tutor_response_schema(spec, intent="check", open_check=True)
    assert "quick_check" not in held["properties"]


def test_live_turn_schema_stays_small_until_a_check_or_figure_is_asked() -> None:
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
        opening = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert opening.status_code == 200, opening.text
        opening_schema = opening.json()["response_schema"]
        assert list(opening_schema["properties"])[0] == "reply"
        assert "quick_check" not in opening_schema["properties"]
        assert "diagram" not in opening_schema["properties"]
        spoken = client.post(
            f"/kc/tutor/sessions/{session_id}/speech",
            json={"content": "Hello. What do you already think?"},
        )
        assert spoken.status_code == 200, spoken.text
        usual = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "I think the bell makes the dog hungry.",
                "turn_id": "speed-1",
                "revision": client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"],
            },
        )
        assert usual.status_code == 200, usual.text
        schema = usual.json()["response_schema"]
        assert list(schema["required"])[0] == "reply"
        assert "quick_check" not in schema["properties"]
        assert "diagram" not in schema["properties"]
        assert "seen" in schema["properties"]
        assert "usual explanation" in usual.json()["system_prompt"]
        assert usual.json()["lesson_messages"]
        decided = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={
                "reply": "The bell starts as a signal that meant nothing.",
                "decision": "stay",
                "turn_id": "speed-1",
                "item_decision": {
                    "reply": "The bell starts as a signal that meant nothing.",
                    "seen": {},
                    "move": "explanation",
                    "item_ids": ["g2"],
                },
            },
        )
        assert decided.status_code == 200, decided.text
        asked = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "Quiz me on the parts.",
                "turn_id": "speed-2",
                "revision": decided.json()["revision"],
                "intent": "check",
                "item_id": "g1",
            },
        )
        assert asked.status_code == 200, asked.text
        check_schema = asked.json()["response_schema"]
        assert "quick_check" in check_schema["properties"]
        assert list(check_schema["properties"])[0] == "reply"
        unused = check_schema["properties"]["quick_check"]["anyOf"][0]
        assert unused["properties"]["present"]["enum"] == [False]
    finally:
        _wipe_zz()


def test_lesson_transcript_still_keeps_sixteen_prior_lines() -> None:
    rows = [{"role": "user" if index % 2 else "assistant", "content": f"line {index}"} for index in range(20)]
    bound = bound_lesson_messages(rows)
    assert MAX_LINES == 16
    assert bound[0]["content"].startswith("Earlier in this lesson")
    assert len(bound) == 17
    assert DEFAULT_TUTOR_MODEL == "gpt-6-luna"
