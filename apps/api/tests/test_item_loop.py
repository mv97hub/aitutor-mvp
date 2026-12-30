"""Goals lesson turns, with scripted tutor objects and no model call."""

import json
import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.main import app
from app.models import KcEvidence, KcGoal, KcSession, KcTurnReceipt
from app.parents import session_star_unit
from tests.test_item_creator import FIXTURE, OUTCOMES, _push, with_depth_lines
from tests.goals_helpers import _clear_progress, _storm, _wipe_zz

client = TestClient(app)


def _spec() -> dict:
    spec = json.loads(FIXTURE.read_text())
    spec["key_items"] = [
        "Unconditioned stimulus and response",
        "Conditioned stimulus and response",
        "Pairing a signal with the unconditioned stimulus",
    ]
    return with_depth_lines(spec)


def _ready(code: str = "zz-item-loop") -> tuple[str, str]:
    created = client.post(
        "/kc/courses",
        json={"code": code, "title": "ZZ item loop", "audience": "12-14", "kind": "mastery", "lesson_format": "items"},
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    assert client.put(f"/kc/courses/{course_id}/outcomes", json={"outcomes": OUTCOMES}).status_code == 200
    node_id = _push(course_id, f"{code}-1", "Classical conditioning")
    stored = client.post(f"/kc/nodes/{node_id}/lesson", json={"result": _spec()})
    assert stored.status_code == 200, stored.text
    ready = client.post(f"/kc/courses/{course_id}/ready")
    assert ready.status_code == 200, ready.text
    return course_id, node_id


def _open(course_id: str, node_id: str) -> dict:
    storm = _storm()
    opened = client.post(
        "/kc/tutor/sessions",
        json={"student_id": str(storm.id), "course_id": course_id, "kc_id": node_id},
    )
    assert opened.status_code == 200, opened.text
    return opened.json()


def _speak(session_id: str) -> dict:
    spoken = client.post(
        f"/kc/tutor/sessions/{session_id}/speech",
        json={"content": "Hello. How can a sound make a dog's mouth water?", "item_decision": {"suggestions": []}},
    )
    assert spoken.status_code == 200, spoken.text
    return spoken.json()


def _turn(session_id: str, answer: str, turn_id: str, **extra) -> dict:
    revision = client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"]
    turned = client.post(
        f"/kc/tutor/sessions/{session_id}/turn",
        json={"answer": answer, "turn_id": turn_id, "revision": revision, **extra},
    )
    assert turned.status_code == 200, turned.text
    return turned.json()


def _decide(session_id: str, turn_id: str, reply: str, item_decision: dict | None = None, **extra) -> dict:
    body = {"reply": reply, "decision": "stay", "turn_id": turn_id, "item_decision": item_decision or {"reply": reply}, **extra}
    decided = client.post(f"/kc/tutor/sessions/{session_id}/decision", json=body)
    assert decided.status_code == 200, decided.text
    return decided.json()


def _check(goal: str, purpose: str, question: str, answer: str) -> dict:
    options = [answer, "Something else entirely", "A third option here"]
    return {
        "present": True,
        "item_ids": [goal],
        "purpose": purpose,
        "question": question,
        "options": options,
        "answer_text": answer,
        "why": "This option matches the lesson.",
        "correct_index": 0,
    }


def test_scripted_lesson_reaches_known_and_the_course_page_shows_it_complete() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-play")
    try:
        progress = client.get(f"/kc/tutor/courses/{course_id}", params={"student_id": str(storm.id)})
        assert progress.status_code == 200, progress.text
        unit = next(item for item in progress.json()["units"] if item["id"] == node_id)
        assert unit["status"] == "not_started"
        opened = _open(course_id, node_id)
        session_id = opened["id"]
        assert opened["recipe"] == "item_walk"
        assert "steering_mode" not in opened
        assert "key_index" not in json.dumps(opened)
        again = _open(course_id, node_id)
        assert again["id"] == session_id
        _speak(session_id)
        progress = client.get(f"/kc/tutor/courses/{course_id}", params={"student_id": str(storm.id)}).json()
        unit = next(item for item in progress["units"] if item["id"] == node_id)
        assert unit["status"] == "in_progress"

        steps = [
            ("g1", "recall", "After training, what is the bell in this lesson?", "The conditioned stimulus", "The bell is the conditioned stimulus."),
            ("g2", "recall", "What happens when the bell is paired with food?", "The bell comes to cause the response", "The neutral stimulus is paired with the unconditioned stimulus again and again."),
            ("g3", "new_case", "A new kennel bell rings and dinner never comes. What happens next?", "The response weakens over time", "The response weakens and can return after a rest."),
        ]
        turn_no = 0
        for goal, purpose, question, answer, child in steps:
            turn_no += 1
            _turn(session_id, child, f"play-{turn_no}")
            decided = _decide(
                session_id,
                f"play-{turn_no}",
                "Here is a quick check.",
                {"reply": "Here is a quick check.", "move": "mcq", "item_ids": [goal], "quick_check": _check(goal, purpose, question, answer), "seen": {}},
            )
            check = decided["items"]["open_check"]
            picked = check["options"].index(answer)
            turn_no += 1
            marked_turn = _turn(session_id, answer, f"play-{turn_no}", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
            last = marked_turn["items"]["last_check"]
            assert last["id"] == check["id"]
            assert last["question"] == question
            assert last["options"] == check["options"]
            assert last["picked_index"] == picked
            assert last["item_ids"] == [goal]
            assert last["answered_seq"]
            assert "open_check" not in marked_turn["items"]
            marked = _decide(session_id, f"play-{turn_no}", "That check is marked.", {"reply": "That check is marked.", "move": "chat", "seen": {}})
            assert marked["messages"][-1]["role"] == "assistant"
            assert marked["messages"][-1]["content"].startswith("That check is marked.")
            started = "made a start" in marked["messages"][-1]["content"] or "made a start" in decided["messages"][-1]["content"]
            assert started
            shown = next(item for item in marked["items"]["goals"] if item["id"] == goal)
            assert shown["depth_shown"] in {"basic", "deeper"}

        deeper_turns = [
            ("g1", [True, True], "The food is the unconditioned stimulus because it causes watering with no learning, and the bell becomes the conditioned stimulus after pairing until the watering happens to the bell alone.", "conditioned stimulus"),
            ("g2", [True, True], "The bell is paired with food until the dog salivates when it hears the bell alone.", "paired with food"),
            ("g3", [True], "If the bell keeps ringing and dinner never comes, the watering weakens because the signal no longer predicts food.", "watering weakens"),
        ]
        decided = None
        for goal, checks_met, child, quote in deeper_turns:
            turn_no += 1
            _turn(session_id, child, f"play-{turn_no}")
            decided = _decide(
                session_id,
                f"play-{turn_no}",
                "Say a little more if you want.",
                {
                    "reply": "Say a little more if you want.",
                    "move": "chat",
                    "seen": {
                        "goals": [
                            {
                                "item_id": goal,
                                "checks_met": checks_met,
                                "own_words_met": True,
                                "quote": quote,
                                "misconception_id": "",
                                "level": 2,
                                "depth": "deeper",
                            }
                        ]
                    },
                },
            )
        assert decided is not None
        assert decided["items"]["ready_to_close"] is True
        assert all(goal["depth_shown"] == "deeper" for goal in decided["items"]["goals"] if goal["priority"] != "stretch")
        finished = client.post(f"/kc/tutor/sessions/{session_id}/items/finish", json={"revision": decided["revision"]})
        assert finished.status_code == 200, finished.text
        assert finished.json()["items"]["finished"]["verdict"] == "known"
        progress = client.get(f"/kc/tutor/courses/{course_id}", params={"student_id": str(storm.id)}).json()
        unit = next(item for item in progress["units"] if item["id"] == node_id)
        assert unit["status"] == "completed"
        assert unit["completed_blocks"] == 3
        db = SessionLocal()
        try:
            session = db.get(KcSession, session_id)
            stars = session_star_unit(session.status, session.block_results, 0, session.scoring_version)
            block_rows = [
                {"id": "g1", "verdict": "known", "outcome": "passed", "passed_on_first_try": True, "attempts": 1},
                {"id": "g2", "verdict": "known", "outcome": "passed", "passed_on_first_try": True, "attempts": 1},
                {"id": "g3", "verdict": "known", "outcome": "passed", "passed_on_first_try": True, "attempts": 1},
            ]
            assert stars == session_star_unit("completed", block_rows, 0, 2)
        finally:
            db.close()
    finally:
        _wipe_zz()


def test_opening_quiz_button_carries_an_outcome_id_and_unknown_ids_are_dropped() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-open")
    try:
        session_id = _open(course_id, node_id)["id"]
        prompt = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert prompt.status_code == 200, prompt.text
        teach = prompt.json()["system_prompt"].split("\n\nWhat to teach\n", 1)[1].split("\n\nThis turn\n", 1)[0]
        assert "Name the four parts of classical conditioning in an example." in teach
        spoken = client.post(
            f"/kc/tutor/sessions/{session_id}/speech",
            json={
                "content": "This is Classical conditioning. Success here is naming the four parts. What do you already think? How do you want to start?",
                "item_decision": {
                    "suggestions": [
                        {"label": "Quiz me on g9", "intent": "check", "item_id": "g9"},
                        {"label": "Quiz me on parts", "intent": "check", "item_id": "g1"},
                        {"label": "Dig deeper", "intent": "deeper", "item_id": "g2"},
                        {"label": "I have a question", "intent": "wonder", "item_id": ""},
                        {"label": "Curious about bell", "intent": "wonder", "item_id": ""},
                        {"label": "Explain pairing", "intent": "again", "item_id": "g2"},
                    ]
                },
            },
        )
        assert spoken.status_code == 200, spoken.text
        buttons = spoken.json()["items"]["buttons"]
        assert len(buttons) == 4
        quiz = next(button for button in buttons if button["intent"] == "check")
        assert quiz["item_id"] == "g1"
        assert quiz["label"] == "Quiz me on parts"
        assert all(button["item_id"] != "g9" for button in buttons)
        assert all(button["label"] != "Explain pairing" for button in buttons)
        refused = client.post(f"/kc/tutor/sessions/{session_id}/items/finish", json={"revision": spoken.json()["revision"]})
        assert refused.status_code == 422
    finally:
        _wipe_zz()


def test_opening_without_tutor_buttons_still_offers_quiz_and_a_question() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-open-fallback")
    try:
        session_id = _open(course_id, node_id)["id"]
        spoken = _speak(session_id)
        buttons = spoken["items"]["buttons"]
        intents = [button["intent"] for button in buttons]
        assert "check" in intents
        assert "wonder" in intents
        assert "deeper" in intents
        quiz = next(button for button in buttons if button["intent"] == "check")
        assert quiz["item_id"] == "g1"
        progress = client.get(f"/kc/tutor/courses/{course_id}", params={"student_id": str(storm.id)})
        assert progress.status_code == 200, progress.text
        unit = next(item for item in progress.json()["units"] if item["id"] == node_id)
        assert unit["goals"]
        assert unit["goals"][0]["text"]
        assert unit["goals"][0]["status"] == "not_yet"
        assert unit["goals"][0]["depth_label"] == "Not yet"
        assert unit["component_depth_label"] == "Not yet"
        assert "key_items" not in unit
    finally:
        _wipe_zz()


def test_open_session_keeps_the_spec_it_started_with() -> None:
    from uuid import UUID

    from app.database import SessionLocal
    from app.item_spec import store_spec
    from app.models import KcNode

    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-freeze")
    try:
        session_id = _open(course_id, node_id)["id"]
        first = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert first.status_code == 200, first.text
        original = "Name the four parts of classical conditioning in an example."
        assert original in first.json()["system_prompt"]
        changed = store_spec(_spec())
        changed["outcomes"][0]["text"] = "Name the four parts after the lesson was edited."
        saved = client.put(f"/kc/nodes/{node_id}/learning-spec", json={"learning_spec": changed})
        assert saved.status_code == 200, saved.text
        later = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert later.status_code == 200, later.text
        assert original in later.json()["system_prompt"]
        assert "Name the four parts after the lesson was edited." not in later.json()["system_prompt"]
        shown = client.get(f"/kc/tutor/sessions/{session_id}")
        assert shown.status_code == 200, shown.text
        assert shown.json()["items"]["goals"][0]["text"] == original
        db = SessionLocal()
        try:
            node = db.get(KcNode, UUID(node_id))
            assert node is not None
            assert node.learning_spec["outcomes"][0]["text"] == "Name the four parts after the lesson was edited."
        finally:
            db.close()
    finally:
        _wipe_zz()


def test_tutor_yes_without_a_check_never_closes_and_help_makes_fragile() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-help")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        own = "The bell is paired with food until the dog salivates when it hears the bell alone."
        _turn(session_id, own, "help-1")
        decided = _decide(
            session_id,
            "help-1",
            "You explained that clearly.",
            {
                "reply": "You explained that clearly.",
                "move": "chat",
                "revealed_item_ids": ["g2"],
                "seen": {
                    "goals": [
                        {
                            "item_id": "g2",
                            "checks_met": [True, True],
                            "own_words_met": True,
                            "quote": "paired with food",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ]
                },
            },
        )
        assert decided["items"]["ready_to_close"] is False
        refused = client.post(f"/kc/tutor/sessions/{session_id}/items/finish", json={"revision": decided["revision"]})
        assert refused.status_code == 422
        stale = client.post(f"/kc/tutor/sessions/{session_id}/items/finish", json={"revision": 0})
        assert stale.status_code == 409
    finally:
        _wipe_zz()


def test_blank_reply_safety_replay_and_dropped_checks() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-hold")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "I think the bell means dinner is coming soon.", "hold-1")
        blank = _decide(session_id, "hold-1", "", {"reply": ""}, reply_unreadable=True)
        assert blank["reply"] == "Say that again?"
        db = SessionLocal()
        try:
            session = db.get(KcSession, session_id)
            assert int((session.item_state or {}).get("scored_through_seq") or 0) == 0
            assert db.query(KcEvidence).filter(KcEvidence.session_id == session.id).count() == 0
        finally:
            db.close()

        _turn(session_id, "The bell means dinner is coming soon for the dog.", "hold-2")
        held = _decide(
            session_id,
            "hold-2",
            "I cannot continue that topic.",
            {"reply": "I cannot continue that topic.", "seen": {"goals": [{"item_id": "g1", "own_words_met": True, "checks_met": [True, True], "quote": "dinner", "level": 1, "depth": "basic"}]}},
            safety_flag="distress",
        )
        assert held["safety_flag"] == "distress"
        db = SessionLocal()
        try:
            assert db.query(KcEvidence).filter(KcEvidence.session_id == session_id).count() == 0
        finally:
            db.close()

        replay_turn = _turn(session_id, "Please give me a check on the bell.", "hold-3")
        first = _decide(
            session_id,
            "hold-3",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "move": "mcq",
                "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus"),
            },
        )
        replay = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={"reply": "Here is a quick check.", "decision": "stay", "turn_id": "hold-3"},
        )
        assert replay.status_code == 200, replay.text
        assert replay.json()["replayed"] is True
        db = SessionLocal()
        try:
            session = db.get(KcSession, session_id)
            assert len((session.item_state or {}).get("checks") or {}) == 1
        finally:
            db.close()
        del replay_turn

        bad = _check("g1", "recall", "What is the bell after the pairing?", "The conditioned stimulus")
        bad["options"] = ["The conditioned stimulus", "Something else entirely"]
        _turn(session_id, "I will try another question now please.", "hold-4", check_id=first["items"]["open_check"]["id"], choice_index=first["items"]["open_check"]["options"].index("The conditioned stimulus"))
        dropped = _decide(session_id, "hold-4", "Choose the option that names the bell.", {"reply": "Choose the option that names the bell.", "quick_check": bad})
        assert "open_check" not in dropped["items"] or dropped["items"].get("open_check", {}).get("id") != "chk_2"
        assert "Choose the option" not in dropped["reply"]
        assert dropped["reply"].startswith("I could not open that check. Type a sentence that answers")
        variables = client.get("/kc/tutor/variables", params={"session_id": session_id})
        assert variables.status_code == 200, variables.text
        rows = {row["name"]: row["value"] for row in variables.json()["variables"]}
        assert rows["dropped_checks"] == "1"
        assert rows["last_dropped_check_reason"] == "option_count"
        assert rows["last_dropped_check_question"] == "What is the bell after the pairing?"
        assert rows["last_dropped_check_recovered"] == "no"
    finally:
        _wipe_zz()


def test_free_chat_course_cannot_open_and_payload_hides_the_key() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-mode")
    try:
        db = SessionLocal()
        try:
            goal = db.get(KcGoal, course_id)
            goal.steering_mode = "free_chat_scored"
            db.commit()
        finally:
            db.close()
        refused = client.post(
            "/kc/tutor/sessions",
            json={"student_id": str(storm.id), "course_id": course_id, "kc_id": node_id},
        )
        assert refused.status_code == 422
        db = SessionLocal()
        try:
            goal = db.get(KcGoal, course_id)
            goal.steering_mode = "tutor_proposes"
            db.commit()
        finally:
            db.close()
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me on the bell please.", "mode-1")
        decided = _decide(
            session_id,
            "mode-1",
            "Here is a quick check.",
            {"reply": "Here is a quick check.", "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus")},
        )
        dumped = json.dumps(decided)
        assert "key_index" not in dumped
        assert '"why"' not in dumped
        assert "steering_mode" not in decided
        variables = client.get("/kc/tutor/variables", params={"session_id": session_id})
        assert variables.status_code == 200, variables.text
        assert any(row["name"] == "steering_mode" for row in variables.json()["variables"])
    finally:
        _wipe_zz()


def test_dispute_voids_a_wrong_key_once() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-dispute")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me on the bell please.", "d-1")
        decided = _decide(
            session_id,
            "d-1",
            "Here is a quick check.",
            {"reply": "Here is a quick check.", "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus")},
        )
        check = decided["items"]["open_check"]
        wrong = 0 if check["options"][0] != "The conditioned stimulus" else 1
        _turn(session_id, check["options"][wrong], "d-2", check_id=check["id"], choice_index=wrong, sureness="certain")
        marked = _decide(session_id, "d-2", "Let us look again.", {"reply": "Let us look again.", "seen": {}})
        assert any(button["intent"] == "dispute" for button in marked["items"]["buttons"])
        _turn(session_id, "I think I'm right", "d-3", intent="dispute")
        reviewed = _decide(
            session_id,
            "d-3",
            "That question was faulty.",
            {"reply": "That question was faulty.", "check_review": {"reviewed": True, "key_stands": False}, "seen": {}},
        )
        assert reviewed["items"]["last_check"]["counted"] == "void"
        db = SessionLocal()
        try:
            session = db.get(KcSession, session_id)
            assert session.item_state["goals"]["g1"]["misses"] == 0
            assert session.item_state["goals"]["g1"]["evidence"]["check"] == "none"
        finally:
            db.close()
    finally:
        _wipe_zz()


def test_placement_and_harness_see_a_goals_lesson() -> None:
    from app.kc_placement import _extract_node_check
    from app.models import KcNode
    from uuid import UUID

    _wipe_zz()
    course_id, node_id = _ready("zz-item-place")
    try:
        db = SessionLocal()
        try:
            node = db.get(KcNode, UUID(node_id))
            check = _extract_node_check(node)
            assert check["input_mode"] == "choice"
            assert check["expected_summary"] == "The conditioned stimulus"
            bare = type("Bare", (), {"blocks": [], "learning_spec": {**_spec(), "fixed_check": {}}, "core_truth": "", "title": "Classical conditioning", "misconceptions": [], "code": "zz"})()
            opened = _extract_node_check(bare)
            assert opened["input_mode"] == "open"
            assert opened["prompt"] == _spec()["outcomes"][0]["text"]
        finally:
            db.close()
        from app import harness

        db = SessionLocal()
        try:
            personas = harness.add_starter_set(db)
            run = harness.create_run(
                db,
                {
                    "course_ids": [course_id],
                    "persona_ids": [str(personas[0]["id"])],
                    "tutor_models": ["gpt-4.1"],
                    "iterations": 1,
                },
            )
            assert run["id"]
            harness.delete_run(db, run["id"])
            db.commit()
        finally:
            db.close()
    finally:
        _wipe_zz()


def test_question_button_label_is_not_a_wonder_and_deeper_leaves_a_next_step() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-question")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        refused = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "I have a question",
                "turn_id": "q-1",
                "revision": client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"],
                "intent": "wonder",
            },
        )
        assert refused.status_code == 422
        shown = client.get(f"/kc/tutor/sessions/{session_id}").json()
        assert all(message["content"] != "I have a question" for message in shown["messages"])
        _turn(session_id, "Quiz me on pairing please.", "q-2", intent="check", item_id="g2")
        decided = _decide(
            session_id,
            "q-2",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "quick_check": _check("g2", "recall", "What happens when the bell is paired with food?", "The bell comes to cause the response"),
            },
        )
        check = decided["items"]["open_check"]
        picked = check["options"].index("The bell comes to cause the response")
        _turn(session_id, "The bell comes to cause the response", "q-3", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
        marked = _decide(session_id, "q-3", "You got the check. Next, explain it in your own words.", {"reply": "You got the check. Next, explain it in your own words.", "seen": {}})
        goal = next(item for item in marked["items"]["goals"] if item["id"] == "g2")
        assert goal["status"] == "working"
        assert goal["depth_shown"] == "basic"
        assert goal["depth_label"] == "Basic"
        prompt = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert "Speak now" in prompt.json()["system_prompt"]
        _turn(session_id, "I want to go one step further on pairing.", "q-4", intent="deeper", item_id="g2")
        deeper = _decide(session_id, "q-4", "Pairing is repeated until the bell alone causes the response.", {"reply": "Pairing is repeated until the bell alone causes the response.", "suggestions": [], "seen": {}})
        assert deeper["items"]["buttons"]
        assert deeper["messages"][-1]["content"].startswith("Pairing is repeated")
    finally:
        _wipe_zz()


def _ready_basic(code: str = "zz-item-basic") -> tuple[str, str]:
    created = client.post(
        "/kc/courses",
        json={"code": code, "title": "ZZ item basic", "audience": "9-11", "kind": "mastery", "lesson_format": "items"},
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    assert client.put(f"/kc/courses/{course_id}/outcomes", json={"outcomes": OUTCOMES}).status_code == 200
    node_id = _push(course_id, f"{code}-1", "Classical conditioning")
    spec = _spec()
    spec["finish_depth"] = "basic"
    stored = client.post(f"/kc/nodes/{node_id}/lesson", json={"result": spec})
    assert stored.status_code == 200, stored.text
    ready = client.post(f"/kc/courses/{course_id}/ready")
    assert ready.status_code == 200, ready.text
    return course_id, node_id


def test_a_basic_lesson_can_finish_at_basic_and_later_rise_to_deeper() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready_basic("zz-item-basic-finish")
    try:
        session_id = _open(course_id, node_id)["id"]
        opened = client.get(f"/kc/tutor/sessions/{session_id}").json()
        assert opened["items"]["finish_depth"] == "basic"
        assert all(goal["depth_label"] == "Not yet" for goal in opened["items"]["goals"])
        _speak(session_id)
        checks = [
            ("g1", "recall", "After training, what is the bell in this lesson?", "The conditioned stimulus"),
            ("g2", "recall", "What happens when the bell is paired with food?", "The bell comes to cause the response"),
            ("g3", "recall", "What happens if the bell keeps ringing and dinner never comes?", "The response weakens over time"),
        ]
        turn_no = 0
        marked = None
        for goal, purpose, question, answer in checks:
            turn_no += 1
            _turn(session_id, f"Quiz me on {goal} please.", f"basic-{turn_no}")
            decided = _decide(
                session_id,
                f"basic-{turn_no}",
                "Here is a quick check.",
                {"reply": "Here is a quick check.", "move": "mcq", "item_ids": [goal], "quick_check": _check(goal, purpose, question, answer), "seen": {}},
            )
            check = decided["items"]["open_check"]
            picked = check["options"].index(answer)
            turn_no += 1
            _turn(session_id, answer, f"basic-{turn_no}", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
            marked = _decide(session_id, f"basic-{turn_no}", "That check is marked.", {"reply": "That check is marked.", "move": "chat", "seen": {}})
        assert marked is not None
        assert marked["items"]["ready_to_close"] is True
        assert all(goal["depth_shown"] == "basic" for goal in marked["items"]["goals"])
        progress = client.get(f"/kc/tutor/courses/{course_id}", params={"student_id": str(storm.id)}).json()
        unit = next(item for item in progress["units"] if item["id"] == node_id)
        assert all(goal["depth_shown"] == "basic" for goal in unit["goals"])
        assert unit["component_depth"] == "basic"
        assert unit["component_depth_label"] == "Basic"
        own = "The pairing is repeated until the bell predicts food, so the signal itself starts to cause the response."
        turn_no += 1
        _turn(session_id, own, f"basic-{turn_no}")
        raised = _decide(
            session_id,
            f"basic-{turn_no}",
            "That is a fuller picture.",
            {
                "reply": "That is a fuller picture.",
                "move": "chat",
                "seen": {
                    "goals": [
                        {
                            "item_id": "g2",
                            "checks_met": [True, True],
                            "own_words_met": True,
                            "quote": "pairing is repeated",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ]
                },
            },
        )
        g2 = next(goal for goal in raised["items"]["goals"] if goal["id"] == "g2")
        assert g2["depth_shown"] == "deeper"
        assert raised["items"]["ready_to_close"] is True
        progress = client.get(f"/kc/tutor/courses/{course_id}", params={"student_id": str(storm.id)}).json()
        unit = next(item for item in progress["units"] if item["id"] == node_id)
        parent_g2 = next(goal for goal in unit["goals"] if goal["id"] == "g2")
        assert parent_g2["depth_shown"] == "deeper"
        assert parent_g2["depth_label"] == "Deeper"
        assert unit["component_depth_label"] == "Basic"
        finished = client.post(f"/kc/tutor/sessions/{session_id}/items/finish", json={"revision": raised["revision"]})
        assert finished.status_code == 200, finished.text
        finished_goals = finished.json()["items"]["finished"]["goals"]
        assert next(goal for goal in finished_goals if goal["id"] == "g2")["depth_label"] == "Deeper"
    finally:
        _wipe_zz()


def test_a_high_level_quiz_stays_basic_and_an_expert_quiz_can_raise_expert() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    created = client.post(
        "/kc/courses",
        json={"code": "zz-item-expert", "title": "ZZ item expert", "audience": "12-14", "kind": "mastery", "lesson_format": "items"},
    )
    assert created.status_code == 200, created.text
    course_id = created.json()["id"]
    assert client.put(f"/kc/courses/{course_id}/outcomes", json={"outcomes": OUTCOMES}).status_code == 200
    node_id = _push(course_id, "zz-item-expert-1", "Classical conditioning")
    spec = _spec()
    spec["finish_depth"] = "expert"
    stored = client.post(f"/kc/nodes/{node_id}/lesson", json={"result": spec})
    assert stored.status_code == 200, stored.text
    ready = client.post(f"/kc/courses/{course_id}/ready")
    assert ready.status_code == 200, ready.text
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me on the new kennel bell.", "ex-1")
        decided = _decide(
            session_id,
            "ex-1",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "quick_check": _check("g3", "new_case", "A new kennel bell rings and dinner never comes. What happens next?", "The response weakens over time"),
            },
        )
        check = decided["items"]["open_check"]
        picked = check["options"].index("The response weakens over time")
        _turn(session_id, "The response weakens over time", "ex-2", check_id=check["id"], choice_index=picked, sureness="certain")
        marked = _decide(session_id, "ex-2", "That check is marked.", {"reply": "That check is marked.", "seen": {}})
        g3 = next(goal for goal in marked["items"]["goals"] if goal["id"] == "g3")
        assert g3["depth_shown"] == "basic"
        assert g3["status"] != "shown"
        assert marked["items"]["ready_to_close"] is False
        _turn(session_id, "Quiz me on the limit of one reading.", "ex-3")
        expert = _decide(
            session_id,
            "ex-3",
            "Here is a careful check.",
            {
                "reply": "Here is a careful check.",
                "quick_check": {
                    **_check(
                        "g3",
                        "best_explanation",
                        "How would a careful reader weigh two readings of what happens when the bell no longer predicts food?",
                        "A careful reader weighs two readings: the link may be gone, or it can return.",
                    ),
                    "depth": "expert",
                },
            },
        )
        expert_check = expert["items"]["open_check"]
        expert_answer = "A careful reader weighs two readings: the link may be gone, or it can return."
        picked = expert_check["options"].index(expert_answer)
        _turn(session_id, expert_answer, "ex-4", check_id=expert_check["id"], choice_index=picked, sureness="certain")
        raised = _decide(session_id, "ex-4", "That check is marked.", {"reply": "That check is marked.", "seen": {}})
        g3 = next(goal for goal in raised["items"]["goals"] if goal["id"] == "g3")
        assert g3["depth_shown"] == "basic"
    finally:
        _wipe_zz()


def test_move_on_teaches_the_next_outcome_and_get_deeper_does_not_requiz() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-move")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me on the parts.", "mv-1", intent="check", item_id="g1")
        decided = _decide(
            session_id,
            "mv-1",
            "Here is a quick check.",
            {"reply": "Here is a quick check.", "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus")},
        )
        check = decided["items"]["open_check"]
        picked = check["options"].index("The conditioned stimulus")
        marked_turn = _turn(session_id, "The conditioned stimulus", "mv-2", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
        assert "A depth just changed" in marked_turn["system_prompt"]
        _decide(session_id, "mv-2", "That check is marked.", {"reply": "That check is marked.", "seen": {}})
        moved = _turn(session_id, "I want to move on to the next outcome.", "mv-3", intent="move_on", item_id="g2")
        assert "A depth just changed" not in moved["system_prompt"]
        assert "move on to the next key success outcome" in moved["system_prompt"]
        assert "Do not offer another check" in moved["system_prompt"]
        dropped = _decide(
            session_id,
            "mv-3",
            "Let's look at how pairing works.",
            {
                "reply": "Let's look at how pairing works.",
                "item_ids": ["g2"],
                "quick_check": _check("g1", "recall", "After training, what is the bell again?", "The conditioned stimulus"),
            },
        )
        assert "open_check" not in dropped["items"]
        deeper = _turn(session_id, "I want to get deeper on pairing.", "mv-4", intent="deeper", item_id="g2")
        assert "Teach more of the next layer" in deeper["system_prompt"]
        taught = _decide(
            session_id,
            "mv-4",
            "Pairing is repeated until the bell predicts food, so the signal starts to cause the response.",
            {
                "reply": "Pairing is repeated until the bell predicts food, so the signal starts to cause the response.",
                "item_ids": ["g2"],
                "quick_check": _check(
                    "g2",
                    "best_explanation",
                    "How does repeated pairing make the bell cause the response by itself?",
                    "The pairing is repeated until the bell predicts food.",
                ),
            },
        )
        assert "open_check" not in taught["items"]
        g1 = next(goal for goal in taught["items"]["goals"] if goal["id"] == "g1")
        assert g1["depth_shown"] == "basic"
    finally:
        _wipe_zz()


def test_opening_fills_quiz_deeper_and_curiosity_when_the_tutor_offers_only_a_question() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-open-fill")
    try:
        session_id = _open(course_id, node_id)["id"]
        spoken = client.post(
            f"/kc/tutor/sessions/{session_id}/speech",
            json={
                "content": "How do you want to start?",
                "item_decision": {
                    "suggestions": [
                        {
                            "label": "I have a question about this very long outcome sentence that will not fit",
                            "intent": "wonder",
                            "item_id": "",
                        }
                    ]
                },
            },
        )
        assert spoken.status_code == 200, spoken.text
        buttons = spoken.json()["items"]["buttons"]
        intents = [button["intent"] for button in buttons]
        labels = [button["label"] for button in buttons]
        assert "check" in intents
        assert "deeper" in intents
        assert "wonder" in intents
        assert any("curious" in label.casefold() or label == "I have a question" for label in labels)
        assert spoken.json()["stage_completion_pct"] == 0
    finally:
        _wipe_zz()


def test_an_unanswered_check_closes_when_the_lesson_moves_on_and_after_finish() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-dismiss-check")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me on the parts.", "d-1", intent="check", item_id="g1")
        decided = _decide(
            session_id,
            "d-1",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus"),
            },
        )
        assert decided["items"]["open_check"]["id"]
        moved = _turn(session_id, "Tell me more about pairing instead.", "d-2")
        assert "open_check" not in moved["items"]
        prompt = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert "Open quick check" not in prompt.json()["system_prompt"] or "No quick check is open." in prompt.json()["system_prompt"]
        decided = _decide(session_id, "d-2", "Pairing means the bell comes with the food.", {"reply": "Pairing means the bell comes with the food.", "seen": {}})
        turn_no = 2
        for goal, purpose, question, answer, child in [
            ("g1", "recall", "After training, what is the bell in this lesson?", "The conditioned stimulus", "The bell is the conditioned stimulus."),
            ("g2", "recall", "What happens when the bell is paired with food?", "The bell comes to cause the response", "The neutral stimulus is paired with the unconditioned stimulus again and again."),
            ("g3", "new_case", "A new kennel bell rings and dinner never comes. What happens next?", "The response weakens over time", "The response weakens and can return after a rest."),
        ]:
            turn_no += 1
            _turn(session_id, child, f"d-{turn_no}")
            opened_check = _decide(
                session_id,
                f"d-{turn_no}",
                "Here is a quick check.",
                {"reply": "Here is a quick check.", "move": "mcq", "item_ids": [goal], "quick_check": _check(goal, purpose, question, answer), "seen": {}},
            )
            check = opened_check["items"]["open_check"]
            picked = check["options"].index(answer)
            turn_no += 1
            _turn(session_id, answer, f"d-{turn_no}", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
            _decide(session_id, f"d-{turn_no}", "That check is marked.", {"reply": "That check is marked.", "move": "chat", "seen": {}})
        for goal, checks_met, child, quote in [
            ("g1", [True, True], "The food is the unconditioned stimulus because it causes watering with no learning, and the bell becomes the conditioned stimulus after pairing until the watering happens to the bell alone.", "conditioned stimulus"),
            ("g2", [True, True], "The bell is paired with food until the dog salivates when it hears the bell alone.", "paired with food"),
            ("g3", [True], "If the bell keeps ringing and dinner never comes, the watering weakens because the signal no longer predicts food.", "watering weakens"),
        ]:
            turn_no += 1
            _turn(session_id, child, f"d-{turn_no}")
            decided = _decide(
                session_id,
                f"d-{turn_no}",
                "Say a little more if you want.",
                {
                    "reply": "Say a little more if you want.",
                    "move": "chat",
                    "seen": {
                        "goals": [
                            {
                                "item_id": goal,
                                "checks_met": checks_met,
                                "own_words_met": True,
                                "quote": quote,
                                "misconception_id": "",
                                "level": 2,
                                "depth": "deeper",
                            }
                        ]
                    },
                },
            )
        assert decided["items"]["ready_to_close"] is True
        turn_no += 1
        _turn(session_id, "Quiz me once more.", f"d-{turn_no}", intent="check", item_id="g1")
        leftover = _decide(
            session_id,
            f"d-{turn_no}",
            "Here is one more check.",
            {
                "reply": "Here is one more check.",
                "quick_check": {
                    **_check(
                        "g1",
                        "best_explanation",
                        "How do the food and the bell work together until the dog waters at the bell alone?",
                        "Pairing repeats until the bell alone starts the learned response.",
                    ),
                    "depth": "deeper",
                },
            },
        )
        assert leftover["items"]["open_check"]["id"]
        finished = client.post(f"/kc/tutor/sessions/{session_id}/items/finish", json={"revision": leftover["revision"]})
        assert finished.status_code == 200, finished.text
        assert "open_check" not in finished.json()["items"]
    finally:
        _wipe_zz()


def test_show_an_example_asks_for_a_different_picture() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-example")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Say it another way.", "e-1", intent="again", item_id="g1")
        _decide(session_id, "e-1", "Think of a relay race: the baton is the signal.", {"reply": "Think of a relay race: the baton is the signal.", "move": "explanation", "seen": {}})
        _turn(session_id, "Show an example", "e-2", intent="example", item_id="g1")
        prompt = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        assert "Show a new example. Do not reuse the last picture, comparison, or example." in prompt
        assert "Last example already used:" in prompt
        assert "relay race" in prompt
        decided = _decide(
            session_id,
            "e-2",
            "A lunch bell at school can become the signal for lining up.",
            {"reply": "A lunch bell at school can become the signal for lining up.", "move": "worked_example", "seen": {}},
        )
        later = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        assert "Last example already used:" in later
        assert "lunch bell" in later
        assert decided["reply"].startswith("A lunch bell")
    finally:
        _wipe_zz()


def test_stuck_while_a_check_is_open_talks_about_that_check() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-stuck-check")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me on the parts.", "s-1", intent="check", item_id="g1")
        decided = _decide(
            session_id,
            "s-1",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus"),
            },
        )
        check = decided["items"]["open_check"]
        _turn(session_id, "I'm stuck", "s-2", intent="stuck")
        prompt = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        assert "Open quick check: After training, what is the bell?" in prompt
        assert "stuck on the open quick check" in prompt
        still = client.get(f"/kc/tutor/sessions/{session_id}").json()
        assert still["items"]["open_check"]["id"] == check["id"]
    finally:
        _wipe_zz()


def test_a_right_quiz_records_basic_and_progress_moves_when_finish_depth_is_met() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-progress")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me on the parts.", "p-1", intent="check", item_id="g1")
        decided = _decide(
            session_id,
            "p-1",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus"),
            },
        )
        check = decided["items"]["open_check"]
        picked = check["options"].index("The conditioned stimulus")
        _turn(session_id, "The conditioned stimulus", "p-2", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
        marked = _decide(session_id, "p-2", "Right. Say it in your own words.", {"reply": "Right. Say it in your own words.", "seen": {}})
        goal = next(item for item in marked["items"]["goals"] if item["id"] == "g1")
        assert goal["depth_shown"] == "basic"
        assert marked["items"]["core_shown"] == 0
        assert any("Reached Basic" in note["text"] for note in marked["items"]["notes"])
        assert "made a start" in marked["reply"]
        _turn(
            session_id,
            "The food is the unconditioned stimulus because it needs no learning, and the bell becomes the conditioned stimulus after pairing until watering happens to the bell alone.",
            "p-3",
        )
        deeper = _decide(
            session_id,
            "p-3",
            "That explanation works.",
            {
                "reply": "That explanation works.",
                "seen": {
                    "goals": [
                        {
                            "item_id": "g1",
                            "checks_met": [True, True],
                            "own_words_met": True,
                            "quote": "conditioned stimulus",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ]
                },
            },
        )
        assert deeper["items"]["core_shown"] == 1
        assert deeper["stage_completion_pct"] > 0
        assert "went deeper" in deeper["reply"]
    finally:
        _wipe_zz()


def test_a_later_wonder_is_offered_even_when_the_tutor_omits_seen_wonder() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-later-wonder")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "I wonder why some stories leave out parts?", "w-later")
        decided = _decide(
            session_id,
            "w-later",
            "Sometimes a teller leaves a part out to keep the focus.",
            {"reply": "Sometimes a teller leaves a part out to keep the focus.", "move": "chat", "seen": {"goals": []}},
        )
        assert decided["items"]["offered_wonder"]["text"]
        assert any(button["intent"] == "save_wonder" for button in decided["items"]["buttons"])
    finally:
        _wipe_zz()


def test_quiz_length_keeps_unique_questions_on_the_same_subject() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-quiz-length")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me with 3 questions", "ql-1", intent="check")
        prompt = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert prompt.status_code == 200, prompt.text
        assert "3 unique question" in prompt.json()["system_prompt"]
        first_question = "What happens when the bell is paired with food?"
        first = _decide(
            session_id,
            "ql-1",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "quick_check": _check("g2", "recall", first_question, "The bell comes to cause the response"),
            },
        )
        check = first["items"]["open_check"]
        assert check["question"] == first_question
        picked = check["options"].index("The bell comes to cause the response")
        _turn(session_id, "The bell comes to cause the response", "ql-2", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
        after = client.get(f"/kc/tutor/sessions/{session_id}/prompt")
        assert "2 unique question" in after.json()["system_prompt"]
        second_question = "Why does the bell start to cause drooling?"
        second = _decide(
            session_id,
            "ql-2",
            "You got the check. Here is another.",
            {
                "reply": "You got the check. Here is another.",
                "quick_check": _check("g2", "best_explanation", second_question, "The bell comes to cause the response"),
            },
        )
        assert second["items"]["open_check"]["question"] == second_question
        picked_two = second["items"]["open_check"]["options"].index("The bell comes to cause the response")
        _turn(
            session_id,
            "The bell comes to cause the response",
            "ql-3",
            check_id=second["items"]["open_check"]["id"],
            choice_index=picked_two,
            sureness="pretty_sure",
        )
        duplicate = _decide(
            session_id,
            "ql-3",
            "You got the check. Here is another.",
            {
                "reply": "You got the check. Here is another.",
                "quick_check": _check("g2", "recall", first_question, "The bell comes to cause the response"),
            },
        )
        assert "open_check" not in duplicate["items"]
        _turn(session_id, "Quiz me with 3 questions", "ql-4", intent="check")
        third_question = "What is the conditioned stimulus in this example?"
        third = _decide(
            session_id,
            "ql-4",
            "Here is a fresh check.",
            {
                "reply": "Here is a fresh check.",
                "quick_check": _check("g1", "recall", third_question, "The bell comes to cause the response"),
            },
        )
        assert third["items"]["open_check"]["question"] == third_question
    finally:
        _wipe_zz()


def test_goals_lesson_overlay_changes_the_next_tutor_prompt() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-overlay")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        before = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        assert "Explanation depth 4 of 5" in before
        saved = client.put(
            f"/kc/tutor/sessions/{session_id}/overlay",
            json={
                "child": {"response_length": "bite_sized"},
                "overarching": {
                    "stay_on_course": "exploratory",
                    "encouragement_style": "minimal",
                    "explanation_depth": 5,
                    "check_in_prompt_style": "brief_ready_check",
                },
            },
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["recipe"] == "item_walk"
        assert saved.json()["session_overlay"]["overarching"]["explanation_depth"] == 5
        after = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        assert "Keep response length bite-sized" in after
        assert "Explanation depth 5 of 5" in after
        assert "you may follow it for a turn" in after
        assert "stay quiet about the praise" in after
        assert "ask if they are ready to go on" in after
        assert "Explanation depth 4 of 5" not in after
        assert "What you remember" in after
    finally:
        _wipe_zz()


def test_checked_diagram_is_stored_and_a_quiz_or_bad_figure_is_dropped() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-diagram")
    boxes = {"kind": "boxes", "layout": "row", "labels": ["Bell", "Food", "Saliva"]}
    try:
        opened = _open(course_id, node_id)
        session_id = opened["id"]
        spoken = client.post(
            f"/kc/tutor/sessions/{session_id}/speech",
            json={
                "content": "A bell can become a signal for food.",
                "item_decision": {"suggestions": [], "diagram": boxes},
            },
        )
        assert spoken.status_code == 200, spoken.text
        opening = spoken.json()["messages"][-1]
        assert opening["content"] == "A bell can become a signal for food."
        assert opening["diagram"] == boxes

        _turn(session_id, "Show me that.", "diagram-1")
        kept = _decide(
            session_id,
            "diagram-1",
            "The bell, then the food, then the saliva.",
            {
                "reply": "The bell, then the food, then the saliva.",
                "move": "explanation",
                "item_ids": ["g1"],
                "diagram": boxes,
                "seen": {},
            },
        )
        assert kept["messages"][-1]["diagram"] == boxes
        detail = client.get(f"/kc/sessions/{session_id}")
        assert detail.status_code == 200, detail.text
        assert detail.json()["messages"][-1]["diagram"] == boxes

        _turn(session_id, "Quiz me.", "diagram-2", intent="check", item_id="g1")
        quiz = _decide(
            session_id,
            "diagram-2",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "move": "mcq",
                "item_ids": ["g1"],
                "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus"),
                "diagram": boxes,
                "seen": {},
            },
        )
        assert quiz["items"]["open_check"]["question"]
        assert "diagram" not in quiz["messages"][-1]
        assert quiz["messages"][-1]["content"] == "Here is a quick check."

        check = quiz["items"]["open_check"]
        picked = check["options"].index("The conditioned stimulus")
        _turn(session_id, "The conditioned stimulus", "diagram-3", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
        marked = _decide(
            session_id,
            "diagram-3",
            "That check is marked. The bell became the conditioned stimulus.",
            {
                "reply": "That check is marked. The bell became the conditioned stimulus.",
                "move": "explanation",
                "item_ids": ["g1"],
                "diagram": {"kind": "boxes", "layout": "row", "labels": ["<b>Bell</b>", "Food"]},
                "seen": {},
            },
        )
        assert marked["messages"][-1]["content"].startswith("That check is marked.")
        assert "diagram" not in marked["messages"][-1]
    finally:
        _wipe_zz()


def test_help_me_reach_a_level_asks_the_tutor_to_teach_and_check_it() -> None:
    _wipe_zz()
    try:
        course_id, node_id = _ready("zz-reach-level")
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        reached = _turn(
            session_id,
            "Help me reach Deeper on Pairing a signal with the unconditioned stimulus",
            "reach-1",
            intent="deeper",
            item_id="g2",
            depth="deeper",
        )
        prompt = reached["system_prompt"]
        assert "The learner tapped Deeper early" in prompt
        assert "Verify Basic first in one quick turn before stepping up" in prompt
        _decide(session_id, "reach-1", "Here is the broader pairing picture.", {"reply": "Here is the broader pairing picture.", "item_ids": ["g2"]})
        typed = _turn(
            session_id,
            "Help me reach Expert on Pairing a signal with the unconditioned stimulus",
            "reach-2",
            item_id="g2",
        )
        assert "The learner tapped Expert early" in typed["system_prompt"]
        assert "Verify Basic first in one quick turn before stepping up" in typed["system_prompt"]
        _decide(session_id, "reach-2", "Here is a wider use of pairing.", {"reply": "Here is a wider use of pairing.", "item_ids": ["g2"]})
        natural = _turn(
            session_id,
            "Help me understand why and how to use Pairing a signal with the unconditioned stimulus",
            "reach-natural",
            item_id="g2",
        )
        assert "The learner tapped Deeper early" in natural["system_prompt"]
        _decide(session_id, "reach-natural", "Let's check the big picture first.", {"reply": "Let's check the big picture first.", "item_ids": ["g2"]})
        ordinary = _turn(session_id, "I want to get deeper on pairing.", "reach-3", intent="deeper", item_id="g2")
        assert "Teach more of the next layer" in ordinary["system_prompt"]
        assert "The learner tapped" not in ordinary["system_prompt"]
    finally:
        _wipe_zz()


def test_a_correct_answer_can_move_an_outcome_from_basic_to_deeper() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-basic-to-deeper")
    try:
        session_id = _open(course_id, node_id)["id"]
        opened = client.get(f"/kc/tutor/sessions/{session_id}").json()
        assert opened["items"]["finish_depth"] == "deeper"
        _speak(session_id)
        _turn(session_id, "Quiz me on pairing please.", "deep-1")
        asked = _decide(
            session_id,
            "deep-1",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "move": "mcq",
                "item_ids": ["g2"],
                "quick_check": _check("g2", "recall", "What happens when the bell is paired with food?", "The bell comes to cause the response"),
                "seen": {},
            },
        )
        check = asked["items"]["open_check"]
        picked = check["options"].index("The bell comes to cause the response")
        _turn(
            session_id,
            "The bell comes to cause the response",
            "deep-2",
            check_id=check["id"],
            choice_index=picked,
            sureness="pretty_sure",
        )
        marked = _decide(session_id, "deep-2", "That check is marked.", {"reply": "That check is marked.", "move": "chat", "seen": {}})
        g2 = next(goal for goal in marked["items"]["goals"] if goal["id"] == "g2")
        assert g2["depth_shown"] == "basic"
        assert marked["items"]["core_shown"] == 0
        follow = _turn(session_id, "Why does the pairing matter?", "deep-3")
        assert "The child picked" not in follow["system_prompt"]
        _decide(session_id, "deep-3", "The pairing is what makes the bell a signal.", {"reply": "The pairing is what makes the bell a signal.", "seen": {}})
        child = "The pairing is repeated until the bell predicts food, so the signal itself starts to cause the response."
        _turn(session_id, child, "deep-4")
        raised = _decide(
            session_id,
            "deep-4",
            "That uses the pairing.",
            {
                "reply": "That uses the pairing.",
                "move": "chat",
                "seen": {
                    "goals": [
                        {
                            "item_id": "g2",
                            "checks_met": [True, False],
                            "own_words_met": True,
                            "quote": "pairing is repeated",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ]
                },
            },
        )
        g2 = next(goal for goal in raised["items"]["goals"] if goal["id"] == "g2")
        assert g2["depth_shown"] == "deeper"
        assert g2["depth_label"] == "Deeper"
    finally:
        _wipe_zz()


def test_a_second_answer_waits_while_the_first_turn_is_still_open() -> None:
    _wipe_zz()
    try:
        course_id, node_id = _ready("zz-one-open-turn")
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        revision = client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"]
        first = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "A point inside the curve is inefficient.", "turn_id": "open-1", "revision": revision},
        )
        assert first.status_code == 200, first.text
        second = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "Help me reach Deeper on Pairing a signal with the unconditioned stimulus",
                "turn_id": "open-2",
                "revision": revision,
                "intent": "deeper",
                "depth": "deeper",
            },
        )
        assert second.status_code == 409, second.text
        held = client.get(f"/kc/tutor/sessions/{session_id}").json()
        user_lines = [message["content"] for message in held["messages"] if message["role"] == "user"]
        assert user_lines[-1] == "A point inside the curve is inefficient."
        assert "Help me reach Deeper" not in user_lines[-1]
    finally:
        _wipe_zz()


def test_an_abandoned_claim_does_not_block_the_next_answer() -> None:
    _wipe_zz()
    try:
        course_id, node_id = _ready("zz-abandoned-claim")
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        revision = client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"]
        first = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "Inside the curve is inefficient.", "turn_id": "stuck-1", "revision": revision},
        )
        assert first.status_code == 200, first.text
        db = SessionLocal()
        try:
            receipt = db.scalar(select(KcTurnReceipt).where(KcTurnReceipt.client_turn_id == "stuck-1"))
            assert receipt is not None
            receipt.created_at = datetime.now(timezone.utc) - timedelta(minutes=5)
            db.commit()
        finally:
            db.close()
        nxt = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "People can make more when they specialize.", "turn_id": "stuck-2", "revision": revision},
        )
        assert nxt.status_code == 200, nxt.text
        decided = _decide(session_id, "stuck-2", "Yes. Specializing lets people make more.")
        replies = [message["content"] for message in decided["messages"] if message["role"] == "assistant"]
        assert replies[-1] == "Yes. Specializing lets people make more."
    finally:
        _wipe_zz()


def test_a_claim_left_behind_by_a_moved_revision_is_dropped() -> None:
    _wipe_zz()
    try:
        course_id, node_id = _ready("zz-stale-revision-claim")
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        revision = client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"]
        first = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "Inside the curve is inefficient.", "turn_id": "old-rev", "revision": revision},
        )
        assert first.status_code == 200, first.text
        db = SessionLocal()
        try:
            session = db.get(KcSession, session_id)
            assert session is not None
            session.revision = int(session.revision or 0) + 1
            db.commit()
            moved = int(session.revision or 0)
        finally:
            db.close()
        late = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={"reply": "Too late.", "decision": "stay", "turn_id": "old-rev", "item_decision": {"reply": "Too late."}},
        )
        assert late.status_code == 409, late.text
        nxt = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "People can make more when they specialize.", "turn_id": "new-rev", "revision": moved},
        )
        assert nxt.status_code == 200, nxt.text
    finally:
        _wipe_zz()


def test_releasing_a_failed_claim_lets_the_same_answer_send_again() -> None:
    _wipe_zz()
    try:
        course_id, node_id = _ready("zz-release-claim")
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        revision = client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"]
        answer = "Inside the curve is inefficient."
        first = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": answer, "turn_id": "fail-1", "revision": revision},
        )
        assert first.status_code == 200, first.text
        released = client.post(
            f"/kc/tutor/sessions/{session_id}/turn/release",
            json={"turn_id": "fail-1"},
        )
        assert released.status_code == 200, released.text
        assert released.json()["released"] is True
        again = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": answer, "turn_id": "fail-2", "revision": revision},
        )
        assert again.status_code == 200, again.text
        held = client.get(f"/kc/tutor/sessions/{session_id}").json()
        user_lines = [message["content"] for message in held["messages"] if message["role"] == "user"]
        assert user_lines.count(answer) == 1
        decided = _decide(session_id, "fail-2", "Right. That point cannot be produced.")
        replies = [message["content"] for message in decided["messages"] if message["role"] == "assistant"]
        assert replies[-1] == "Right. That point cannot be produced."
    finally:
        _wipe_zz()


def test_proactive_depth_pathway_steering_and_depth_aligned_evidence() -> None:
    from app.item_loop import new_item_state, steering_notes
    from app.item_score import raise_depth, recompute

    # 1. Basic lesson: meeting finish_depth offers Deeper next (never jumping straight to Expert).
    basic_spec = with_depth_lines(json.loads(FIXTURE.read_text()))
    basic_spec["finish_depth"] = "basic"
    basic_state = new_item_state(basic_spec)
    for goal in basic_state["goals"].values():
        raise_depth(goal, "basic", False)
    recompute(basic_state)
    basic_notes = " ".join(steering_notes(basic_state, basic_spec, {}))
    assert "optionally try for Deeper (Why & Use)" in basic_notes
    assert "try for Expert" not in basic_notes

    # 2. Deeper lesson: below finish_depth steps up proactively, adjacent tap teaches directly, and ready_to_close offers Expert.
    deeper_spec = with_depth_lines(json.loads(FIXTURE.read_text()))
    deeper_spec["finish_depth"] = "deeper"
    deeper_state = new_item_state(deeper_spec)
    raise_depth(deeper_state["goals"]["g1"], "basic", False)
    deeper_state["last_depth_changes"] = [{"id": "g1", "depth_shown": "basic", "before_depth": 0}]
    recompute(deeper_state)
    mid_notes = " ".join(steering_notes(deeper_state, deeper_spec, {}))
    assert "proactively launch the Deeper (Why & Use) bridge now" in mid_notes
    # Adjacent pill tap (Basic -> Deeper) teaches directly without foundation check.
    deeper_state["last_intent"] = "deeper"
    deeper_state["last_item_id"] = "g1"
    deeper_state["last_requested_depth"] = "deeper"
    adj_notes = " ".join(steering_notes(deeper_state, deeper_spec, {}))
    assert "Teach the Deeper layer on the named outcome" in adj_notes
    assert "foundation check" not in adj_notes

    deeper_state["last_intent"] = ""
    deeper_state["last_requested_depth"] = ""
    for goal in deeper_state["goals"].values():
        raise_depth(goal, "deeper", False)
        goal["evidence"]["own_words"] = "independent"
    recompute(deeper_state)
    ready_notes = " ".join(steering_notes(deeper_state, deeper_spec, {}))
    assert "optionally try for Expert (Limits & Teach)" in ready_notes

    # 3. Expert lesson: once Expert is reached, no higher stretch rung is offered.
    expert_spec = with_depth_lines(json.loads(FIXTURE.read_text()))
    expert_spec["finish_depth"] = "expert"
    expert_state = new_item_state(expert_spec)
    for goal in expert_state["goals"].values():
        raise_depth(goal, "expert", False)
        goal["evidence"]["own_words"] = "independent"
    recompute(expert_state)
    ceiling_notes = " ".join(steering_notes(expert_state, expert_spec, {}))
    assert "no higher depth exists" in ceiling_notes
    assert "optionally try for" not in ceiling_notes

    # 4. Depth-aligned evidence rows in live session payload (item_session_out).
    _wipe_zz()
    try:
        course_id, node_id = _ready("zz-depth-evidence")
        session = _open(course_id, node_id)
        ev = session["items"]["goals"][0]["evidence"]
        assert [row["kind"] for row in ev] == ["basic", "deeper"]
        assert [row["label"] for row in ev] == ["Big Picture", "Why & Use"]
        assert all(row["state"] == "open" for row in ev)
    finally:
        _wipe_zz()


def test_student_depth_path_ux_payload_check_steering_and_almost_there_nudge() -> None:
    from app.item_loop import (
        _requested_depth_from_text,
        new_item_state,
        quiz_request_count,
        steering_notes,
    )
    from app.item_score import raise_depth, recompute

    # 1. Depth-targeted check parsing & quiz request count
    assert _requested_depth_from_text("Test me with a Basic challenge on pairing") == "basic"
    assert _requested_depth_from_text("Test me with a Deeper challenge on pairing") == "deeper"
    assert _requested_depth_from_text("Test me with an Expert challenge on pairing") == "expert"
    assert quiz_request_count("Test me with a Deeper challenge on pairing", "check") == 1
    assert quiz_request_count("Test me with an Expert challenge on pairing", "check") == 1

    # 2. Depth-aware check steering: targeted Deeper/Expert check + early higher-pill foundation check
    spec = with_depth_lines(json.loads(FIXTURE.read_text()))
    spec["finish_depth"] = "deeper"
    state = new_item_state(spec)
    state["last_intent"] = "check"
    state["last_item_id"] = "g1"
    state["last_requested_depth"] = "expert"
    early_notes = " ".join(steering_notes(state, spec, {}))
    assert "foundation check" in early_notes.lower()
    assert "Basic" in early_notes

    raise_depth(state["goals"]["g1"], "basic", False)
    recompute(state)
    state["last_requested_depth"] = "deeper"
    targeted_notes = " ".join(steering_notes(state, spec, {}))
    assert "Deeper" in targeted_notes
    assert "foundation check" not in targeted_notes.lower()

    # 3. Live session payload: depth_hints, active_goal_id, pathway.next_steps, open_check.depth, and Phase 3 nudge
    _wipe_zz()
    try:
        course_id, node_id = _ready("zz-depth-path-ux")
        session = _open(course_id, node_id)
        session_id = session["id"]
        items = session["items"]
        assert items["active_goal_id"] == items["goals"][0]["id"]
        assert set(items["goals"][0]["depth_hints"].keys()) == {"basic", "deeper", "expert"}
        assert all(bool(v.strip()) for v in items["goals"][0]["depth_hints"].values())
        assert items["pathway"]["all_core_met"] is False
        assert items["pathway"]["active_goal_id"] == items["active_goal_id"]
        assert len(items["pathway"]["next_steps"]) >= 1
        assert items["pathway"]["next_steps"][0]["depth"] == "basic"

        # Opening speech + depth-targeted Deeper check carries open_check.depth
        _speak(session_id)
        rev = client.get(f"/kc/tutor/sessions/{session_id}").json()["revision"]
        turn_check = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={
                "answer": "Test me with a Deeper challenge on this outcome.",
                "intent": "check",
                "item_id": items["goals"][0]["id"],
                "depth": "deeper",
                "turn_id": "ux-chk-1",
                "revision": rev,
            },
        )
        assert turn_check.status_code == 200, turn_check.text
        check_dec = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={
                "reply": "Try this scenario.",
                "decision": "stay",
                "turn_id": "ux-chk-1",
                "item_decision": {
                    "reply": "Try this scenario.",
                    "move": "quick_check",
                    "item_ids": [items["goals"][0]["id"]],
                    "quick_check": {
                        "present": True,
                        "question": "Suppose a town leaves half its tractors idle during harvest. Why does this place it inside its production curve?",
                        "options": [
                            "Because available resources are underused, so total output stays below productive capacity.",
                            "Because idle tractors immediately shift the entire production frontier outward.",
                            "Because opportunity cost drops to zero whenever factories run at full speed.",
                        ],
                        "correct_index": 0,
                        "answer_text": "Because available resources are underused, so total output stays below productive capacity.",
                        "purpose": "new_case",
                        "item_ids": [items["goals"][0]["id"]],
                        "depth": "deeper",
                    },
                },
            },
        )
        assert check_dec.status_code == 200, check_dec.text
        assert check_dec.json()["items"]["open_check"]["depth"] == "deeper"
        # While a quick check is open, pathway.next_steps stays quiet so the check owns the focus.
        assert check_dec.json()["items"]["pathway"]["next_steps"] == []

        # Skip check to test Phase 3 almost_there_nudge on a too_short typed reply
        rev2 = check_dec.json()["revision"]
        skip_turn = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "Skip this check", "intent": "continue", "turn_id": "ux-skip", "revision": rev2},
        )
        assert skip_turn.status_code == 200, skip_turn.text
        skip_dec = _decide(session_id, "ux-skip", "No problem, let us talk it through.")
        rev3 = skip_dec["revision"]

        short_turn = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "Bell causes drooling.", "turn_id": "ux-short", "revision": rev3},
        )
        assert short_turn.status_code == 200, short_turn.text
        short_dec = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={
                "reply": "Good start.",
                "decision": "stay",
                "turn_id": "ux-short",
                "item_decision": {
                    "reply": "Good start.",
                    "move": "probe",
                    "item_ids": [items["goals"][0]["id"]],
                    "seen": {
                        "goals": [
                            {
                                "item_id": items["goals"][0]["id"],
                                "checks_met": [True, True],
                                "own_words_met": True,
                                "quote": "Bell causes drooling",
                                "misconception_id": "",
                                "level": 2,
                                "depth": "deeper",
                            }
                        ],
                        "help_requested": False,
                        "question_asked": False,
                    },
                },
            },
        )
        assert short_dec.status_code == 200, short_dec.text
        # Next turn's private L2 prompt receives the almost_there_nudge with zero rubric leakage!
        rev4 = short_dec.json()["revision"]
        followup_turn = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "The bell is called the conditioned stimulus and the food is the unconditioned stimulus.", "turn_id": "ux-nudge-check", "revision": rev4},
        )
        assert followup_turn.status_code == 200, followup_turn.text
        followup_prompt = followup_turn.json()["system_prompt"]
        _, followup_suffix = followup_prompt.split("\n\nThis turn\n", 1)
        assert "Gentle follow-up cue:" in followup_suffix
        assert "brief start" in followup_suffix
        for forbidden in ("word floor", "checks_met", "capped", "scorer"):
            assert forbidden not in followup_suffix.lower()
        # Recall-only reply aiming for Deeper gets capped to Basic -> triggers capped almost_there_nudge!
        capped_dec = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={
                "reply": "Nice naming of the parts.",
                "decision": "stay",
                "turn_id": "ux-nudge-check",
                "item_decision": {
                    "reply": "Nice naming of the parts.",
                    "move": "probe",
                    "item_ids": [items["goals"][0]["id"]],
                    "seen": {
                        "goals": [
                            {
                                "item_id": items["goals"][0]["id"],
                                "checks_met": [True, True],
                                "own_words_met": True,
                                "quote": "conditioned stimulus",
                                "misconception_id": "",
                                "level": 2,
                                "depth": "deeper",
                            }
                        ],
                        "help_requested": False,
                        "question_asked": False,
                    },
                },
            },
        )
        assert capped_dec.status_code == 200, capped_dec.text
        rev5 = capped_dec.json()["revision"]
        capped_followup = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "Can you give me a hint on why?", "turn_id": "ux-capped-check", "revision": rev5},
        )
        assert capped_followup.status_code == 200, capped_followup.text
        capped_prompt = capped_followup.json()["system_prompt"]
        _, capped_suffix = capped_prompt.split("\n\nThis turn\n", 1)
        assert "Gentle follow-up cue:" in capped_suffix
        assert "captured the Basic big picture while aiming toward Deeper" in capped_suffix
        for forbidden in ("word floor", "checks_met", "capped", "scorer"):
            assert forbidden not in capped_suffix.lower()
        # Clean decision clears almost_there_nudge so it does not repeat forever.
        cleared_dec = _decide(session_id, "ux-capped-check", "Let us unpack why pairing makes the bell predict food.")
        rev6 = cleared_dec["revision"]
        after_turn = client.post(
            f"/kc/tutor/sessions/{session_id}/turn",
            json={"answer": "Got it, thanks!", "turn_id": "ux-after-clear", "revision": rev6},
        )
        assert after_turn.status_code == 200, after_turn.text
        assert "Gentle follow-up cue:" not in after_turn.json()["system_prompt"]
    finally:
        _wipe_zz()


def test_curiosity_prompts_use_saved_hooks_key_items_misconceptions_and_clean_outcomes() -> None:
    from app.item_loop import _curiosity_prompts, new_item_state
    from app.models import KcNode

    # 1. Existing saved classical conditioning spec surfaces authored hook, big question, and misconception.
    cc_spec = _spec()
    cc_node = KcNode(title="Classical conditioning", code="cc-curious", learning_spec=cc_spec)
    cc_prompts = _curiosity_prompts(cc_spec, new_item_state(cc_spec), cc_node)
    assert len(cc_prompts) == 3
    assert "Why might the sound of a dentist's drill make someone tense before anything touches them?" in cc_prompts
    assert "How can a sound make a dog's mouth water?" in cc_prompts
    assert any(q.startswith("Wait — is it actually true that ") for q in cc_prompts)
    assert len({" ".join(q.casefold().split()[:3]) for q in cc_prompts}) == len(cc_prompts)

    # 2. Existing saved Ancient Greece spec WITH key_items and misconceptions (no hooks needed).
    greece_spec = {
        "version": 2,
        "big_question": "How did myths and religion shape daily life in ancient Greece?",
        "hooks": [],
        "finish_depth": "deeper",
        "key_items": [
            {"text": "Athena and Poseidon's contest for Athens"},
            {"text": "Mount Olympus and the twelve Olympians"},
            {"text": "Greek temples, sacrifices, and civic festivals"},
        ],
        "outcomes": [
            {
                "id": "g1",
                "text": "Compare the events told in the Athena and Poseidon myth with how Athenians worshipped Athena.",
                "misconceptions": [{"id": "m1", "text": "Ancient Greeks saw their gods as perfectly fair and all-good."}],
            },
            {
                "id": "g2",
                "text": "Use a different detail from the myth, festival, or temple to explain Greek religious practice.",
                "misconceptions": [],
            },
        ],
    }
    greece_node = KcNode(title="Myths, Gods, and Religious Practice", code="gr-1", learning_spec=greece_spec)
    greece_prompts = _curiosity_prompts(greece_spec, new_item_state(greece_spec), greece_node)
    assert len(greece_prompts) == 3
    assert any("Athena and Poseidon" in q for q in greece_prompts)
    assert any("perfectly fair and all-good" in q for q in greece_prompts)
    for q in greece_prompts:
        assert q.endswith("?")
        assert "what should i know about" not in q.casefold()
        assert not q.endswith(",?")
        assert not q.casefold().endswith(" and?")

    # 3. Worst-case legacy Ancient Greece spec with NO hooks, NO key_items, and NO misconceptions — only imperative outcomes!
    legacy_spec = {
        "version": 1,
        "big_question": "",
        "hooks": [],
        "key_items": [],
        "outcomes": [
            {"id": "g1", "text": "Compare the events told in the Athena and Poseidon myth with how Athenians worshipped Athena."},
            {"id": "g2", "text": "Use a different detail from the myth, festival, or temple to explain Greek religious practice."},
            {"id": "g3", "text": "Use a different detail from the myth, such as the olive tree or Parthenon."},
        ],
    }
    legacy_prompts = _curiosity_prompts(legacy_spec, new_item_state(legacy_spec), greece_node)
    assert len(legacy_prompts) >= 3
    assert len({" ".join(q.casefold().split()[:3]) for q in legacy_prompts}) == len(legacy_prompts)
    for q in legacy_prompts:
        assert q.endswith("?")
        assert "what should i know about" not in q.casefold()
        assert "about compare" not in q.casefold()
        assert "about use" not in q.casefold()
        assert not q.endswith(",?")
        assert not q.casefold().endswith(" and?")


def test_dropped_check_does_not_ask_to_choose_and_debug_keeps_the_reason() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-drop-reply")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        first_question = "After training, what is the bell?"
        _turn(session_id, "Quiz me with 1 question", "drop-1", intent="check", item_id="g1")
        first = _decide(
            session_id,
            "drop-1",
            "Here is a quick check.",
            {"reply": "Here is a quick check.", "quick_check": _check("g1", "recall", first_question, "The conditioned stimulus")},
        )
        check = first["items"]["open_check"]
        picked = check["options"].index("The conditioned stimulus")
        _turn(session_id, "The conditioned stimulus", "drop-2", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
        _decide(session_id, "drop-2", "That check is marked.", {"reply": "That check is marked.", "seen": {}})

        _turn(session_id, "Test me with a Basic challenge on naming the bell.", "drop-3", intent="check", item_id="g1", depth="basic")
        preview = client.post(
            f"/kc/tutor/sessions/{session_id}/quick-check/preview",
            json={
                "reply": "Choose the option that best explains the bell.",
                "quick_check": _check("g1", "recall", first_question, "The conditioned stimulus"),
            },
        )
        assert preview.status_code == 200, preview.text
        assert preview.json()["kept"] is False
        assert preview.json()["reason"] == "question_copied_earlier_line"
        dropped = _decide(
            session_id,
            "drop-3",
            "Choose the option that best explains the bell.",
            {
                "reply": "Choose the option that best explains the bell.",
                "quick_check": _check("g1", "recall", first_question, "The conditioned stimulus"),
            },
        )
        assert "open_check" not in dropped["items"]
        assert "Choose the option" not in dropped["reply"]
        assert (
            "sentence" in dropped["reply"].casefold()
            or "own words" in dropped["reply"].casefold()
            or dropped["reply"].startswith("I could not open that check.")
        )
        rows = {row["name"]: row["value"] for row in client.get("/kc/tutor/variables", params={"session_id": session_id}).json()["variables"]}
        assert rows["last_dropped_check_reason"] == "question_copied_earlier_line"
        assert rows["last_dropped_check_question"] == first_question
        assert rows["last_dropped_check_recovered"] == "no"

        _turn(session_id, "Quiz me with 1 question", "drop-4", intent="check", item_id="g1")
        recovered = client.post(
            f"/kc/tutor/sessions/{session_id}/decision",
            json={
                "reply": "Here is a fresh check.",
                "decision": "stay",
                "turn_id": "drop-4",
                "item_decision": {
                    "reply": "Here is a fresh check.",
                    "quick_check": {
                        **_check(
                            "g1",
                            "best_explanation",
                            "How does the bell come to cause watering after it is paired with food?",
                            "Pairing causes the bell to start the learned watering by itself.",
                        ),
                        "depth": "deeper",
                    },
                },
                "prior_dropped_check_reason": "question_copied_earlier_line",
                "prior_dropped_check_question": first_question,
            },
        )
        assert recovered.status_code == 200, recovered.text
        body = recovered.json()
        assert body["items"]["open_check"]["question"] == "How does the bell come to cause watering after it is paired with food?"
        assert body["items"]["open_check"]["depth"] == "deeper"
        rows = {row["name"]: row["value"] for row in client.get("/kc/tutor/variables", params={"session_id": session_id}).json()["variables"]}
        assert rows["last_dropped_check_recovered"] == "yes"
        assert rows["last_dropped_check_question"] == first_question
    finally:
        _wipe_zz()


def test_repeated_own_words_write_after_a_best_explanation_check_is_already_done() -> None:
    """A Deeper why-card stores own_words on the turn. The decision must not 409 on that key."""
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-own-words-once")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me with 1 question", "once-1", intent="check", item_id="g2")
        opened = _decide(
            session_id,
            "once-1",
            "Here is a why check.",
            {
                "reply": "Here is a why check.",
                "quick_check": {
                    **_check(
                        "g2",
                        "best_explanation",
                        "How does repeated pairing make the bell cause the response by itself?",
                        "The pairing is repeated until the bell predicts food.",
                    ),
                    "depth": "deeper",
                },
            },
        )
        check = opened["items"]["open_check"]
        answer = "The pairing is repeated until the bell predicts food."
        picked = check["options"].index(answer)
        marked = _turn(
            session_id,
            answer,
            "once-2",
            check_id=check["id"],
            choice_index=picked,
            sureness="pretty_sure",
        )
        child_seq = next(message["seq"] for message in reversed(marked["messages"]) if message["role"] == "user")
        decision_body = {
            "reply": "That check is marked.",
            "decision": "stay",
            "turn_id": "once-2",
            "item_decision": {
                "reply": "That check is marked.",
                "seen": {
                    "goals": [
                        {
                            "item_id": "g2",
                            "checks_met": [True, True],
                            "own_words_met": True,
                            "quote": "pairing is repeated",
                            "misconception_id": "",
                            "level": 2,
                            "depth": "deeper",
                        }
                    ]
                },
            },
        }
        decided = client.post(f"/kc/tutor/sessions/{session_id}/decision", json=decision_body)
        assert decided.status_code == 200, decided.text
        replayed = client.post(f"/kc/tutor/sessions/{session_id}/decision", json=decision_body)
        assert replayed.status_code == 200, replayed.text
        db = SessionLocal()
        try:
            rows = list(
                db.scalars(
                    select(KcEvidence).where(
                        KcEvidence.session_id == uuid.UUID(session_id),
                        KcEvidence.item_id == "g2",
                        KcEvidence.kind == "own_words",
                        KcEvidence.message_seq == child_seq,
                    )
                )
            )
            assert len(rows) == 1
            assert rows[0].status == "counted"
        finally:
            db.close()
    finally:
        _wipe_zz()


def test_giveaway_reply_is_rewritten_and_the_card_still_opens() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-salvage-check")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me with 1 question", "salvage-1", intent="check", item_id="g1")
        decided = _decide(
            session_id,
            "salvage-1",
            "The conditioned stimulus is the right idea. Choose the option that fits.",
            {
                "reply": "The conditioned stimulus is the right idea. Choose the option that fits.",
                "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus"),
            },
        )
        assert decided["items"]["open_check"]["question"] == "After training, what is the bell?"
        assert "The conditioned stimulus" not in decided["reply"]
        assert decided["reply"] == "Choose the option that fits best."
        rows = {row["name"]: row["value"] for row in client.get("/kc/tutor/variables", params={"session_id": session_id}).json()["variables"]}
        assert rows["last_dropped_check_reason"] == "reply_gave_away_answer"
        assert rows["last_dropped_check_recovered"] == "yes"
        assert rows["dropped_checks"] in {"0", "None", ""}
    finally:
        _wipe_zz()


