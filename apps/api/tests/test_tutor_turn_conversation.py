"""Tutor turn conversation, one complete operation, replay, and server scoring."""

import json
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.main import app
from app.models import KcEvidence
from tests.goals_helpers import _clear_progress, _storm, _wipe_zz
from tests.test_item_prompt import _ready_goals

client = TestClient(app)


def _open_lesson() -> tuple[str, str, str]:
    storm = _storm()
    _clear_progress(storm.id)
    course, node_id = _ready_goals()
    opened = client.post(
        "/kc/tutor/sessions",
        json={"student_id": str(storm.id), "course_id": course["id"], "kc_id": node_id},
    )
    assert opened.status_code == 200, opened.text
    return course["id"], node_id, opened.json()["id"]


def test_opening_answer_check_replay_and_prior_lines_stay_on_the_server() -> None:
    _wipe_zz()
    try:
        _course_id, _node_id, session_id = _open_lesson()
        opening = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert opening.status_code == 200, opening.text
        assert opening.json()["user_message"] == "Open the lesson."
        assert opening.json()["lesson_messages"] == []
        assert "No earlier lesson lines yet." in opening.json()["system_prompt"]
        assert "What just happened" in opening.json()["system_prompt"]

        spoken = client.post(
            f"/kc/tutor/sessions/{session_id}/speech/complete",
            json={
                "content": "Hello. What do you already think about the bell?",
                "item_decision": {"reply": "Hello. What do you already think about the bell?", "suggestions": []},
                "system_prompt": opening.json()["system_prompt"],
                "log_messages": [{"role": "user", "content": "Open the lesson."}],
                "model": "gpt-6-luna",
                "input_tokens": 11,
                "output_tokens": 7,
                "cached_tokens": 0,
            },
        )
        assert spoken.status_code == 200, spoken.text
        assert spoken.json()["messages"][-1]["role"] == "assistant"
        chat = client.get(f"/kc/sessions/{session_id}")
        assert chat.status_code == 200, chat.text
        assert chat.json()["prompts"], chat.text
        assert chat.json()["prompts"][-1]["model"] == "gpt-6-luna"

        revision = client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"]
        first = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "I think the bell makes the dog hungry.",
                "turn_id": "talk-1",
                "revision": revision,
            },
        )
        assert first.status_code == 200, first.text
        prior = first.json()["lesson_messages"]
        assert any(row["role"] == "assistant" and "What do you already think" in row["content"] for row in prior)
        assert "Hello. What do you already think about the bell?" in first.json()["system_prompt"]
        assert "I think the bell makes the dog hungry." not in json.dumps(prior)
        assert "What just happened" in first.json()["system_prompt"]

        seen = {
            "goals": [
                {
                    "item_id": "g2",
                    "checks_met": [True, True],
                    "own_words_met": True,
                    "quote": "The bell makes the dog hungry",
                    "misconception_id": "",
                    "level": 1,
                    "depth": "basic",
                }
            ],
            "help_requested": False,
            "question_asked": False,
            "wonder": "",
            "off_course": False,
            "affect": "engaged",
            "skill_signals": [],
            "profile_signals": [],
        }
        decided = client.post(
            f"/kc/tutor/sessions/{session_id}/turn/complete",
            json={
                "reply": "The bell starts as a signal that meant nothing.",
                "decision": "stay",
                "turn_id": "talk-1",
                "item_decision": {
                    "reply": "The bell starts as a signal that meant nothing.",
                    "seen": seen,
                    "move": "explanation",
                    "item_ids": ["g2"],
                },
                "system_prompt": first.json()["system_prompt"],
                "log_messages": [*prior, {"role": "user", "content": first.json()["user_message"]}],
                "model": "gpt-6-luna",
                "input_tokens": 21,
                "output_tokens": 9,
            },
        )
        assert decided.status_code == 200, decided.text
        g2 = next(goal for goal in decided.json()["items"]["goals"] if goal["id"] == "g2")
        assert g2["depth_shown"] in {"basic", "deeper", "expert", ""}
        db = SessionLocal()
        try:
            evidence = list(db.scalars(select(KcEvidence).where(KcEvidence.session_id == uuid.UUID(session_id))))
            assert evidence, "scoring should write goals evidence on the server"
        finally:
            db.close()
        stored = client.get(f"/kc/sessions/{session_id}").json()
        assert stored["prompts"]
        assert stored["prompts"][-1]["model"] == "gpt-6-luna"
        assert stored["prompts"][-1]["messages"]
        assert any(
            isinstance(item, dict) and "What do you already think" in str(item.get("content") or "")
            for item in stored["prompts"][-1]["messages"]
        )
        assert stored["token_usage"]["turns"]

        replay_turn = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "I think the bell makes the dog hungry.",
                "turn_id": "talk-1",
                "revision": revision,
            },
        )
        assert replay_turn.status_code == 200, replay_turn.text
        assert replay_turn.json()["replayed"] is True
        replay_complete = client.post(
            f"/kc/tutor/sessions/{session_id}/turn/complete",
            json={
                "reply": "A different reply must not replace the saved one.",
                "decision": "stay",
                "turn_id": "talk-1",
                "item_decision": {"reply": "A different reply must not replace the saved one."},
            },
        )
        assert replay_complete.status_code == 200, replay_complete.text
        assert replay_complete.json()["replayed"] is True
        replies = [message["content"] for message in replay_complete.json()["messages"] if message["role"] == "assistant"]
        assert replies[-1].startswith("The bell starts as a signal that meant nothing.")
        assert "A different reply must not replace the saved one." not in replies[-1]

        asked = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "Quiz me on the parts.",
                "turn_id": "talk-2",
                "revision": decided.json()["revision"],
                "intent": "check",
                "item_id": "g1",
            },
        )
        assert asked.status_code == 200, asked.text
        opened_check = client.post(
            f"/kc/tutor/sessions/{session_id}/turn/complete",
            json={
                "reply": "Here is a quick check.",
                "decision": "stay",
                "turn_id": "talk-2",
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
                "turn_id": "talk-3",
                "revision": opened_check.json()["revision"],
                "check_id": check["id"],
                "choice_index": picked,
                "sureness": "pretty_sure",
            },
        )
        assert marked.status_code == 200, marked.text
        assert marked.json()["items"]["last_check"]["correct"] is True
        later_prior = marked.json()["lesson_messages"]
        assert any(row["role"] == "user" and "bell makes the dog hungry" in row["content"] for row in later_prior)
        assert any(row["role"] == "assistant" and "quick check" in row["content"] for row in later_prior)
        assert marked.json()["user_message"] == "The conditioned stimulus"
        finished_check = client.post(
            f"/kc/tutor/sessions/{session_id}/turn/complete",
            json={
                "reply": "That check is marked.",
                "decision": "stay",
                "turn_id": "talk-3",
                "item_decision": {"reply": "That check is marked.", "seen": {}},
                "system_prompt": marked.json()["system_prompt"],
                "log_messages": later_prior,
                "model": "gpt-6-luna",
                "input_tokens": 8,
                "output_tokens": 4,
            },
        )
        assert finished_check.status_code == 200, finished_check.text
        g1 = next(goal for goal in finished_check.json()["items"]["goals"] if goal["id"] == "g1")
        assert g1["depth_shown"] in {"basic", "deeper", "expert"}
    finally:
        _wipe_zz()
