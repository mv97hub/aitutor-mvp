"""Basic-check taps, walkthrough card promises, and stuck clearing. No model call."""

from uuid import UUID

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.item_loop import consider_quick_check, learner_reply_after_drop
from app.main import app
from app.models import KcSession
from tests.goals_helpers import _clear_progress, _storm, _wipe_zz
from tests.test_item_loop import _check, _decide, _open, _ready, _speak, _turn
from tests.test_item_memory import _lesson_items, _remember, _wipe_memory

client = TestClient(app)

SPEC = {
    "outcomes": [
        {"id": "g1", "text": "Name the conditioned stimulus."},
        {"id": "g2", "text": "Explain pairing."},
    ]
}


def _raw(question: str, answer: str = "The conditioned stimulus") -> dict:
    return _check("g1", "recall", question, answer)


def test_explicit_check_keeps_the_card_while_stuck_and_tutor_quiz_stays_blocked() -> None:
    check = _raw("After training, what is the bell in this lesson?")
    stuck = {"memory_stuck_now": True, "help_now": True, "last_intent": ""}
    kept, reason, _question, _spoken = consider_quick_check(check, "Here is a quiz.", stuck, SPEC, [])
    assert kept is None
    assert reason == "stuck_needs_help"

    asked = {"memory_stuck_now": True, "help_now": True, "last_intent": "check"}
    kept, reason, _question, _spoken = consider_quick_check(check, "Here is a quiz.", asked, SPEC, [])
    assert kept is not None
    assert reason == ""

    retry = {"memory_stuck_now": True, "last_intent": "retry"}
    kept, reason, _question, _spoken = consider_quick_check(check, "Here is a quiz.", retry, SPEC, [])
    assert kept is not None
    assert reason == ""


def test_walkthrough_drop_does_not_keep_try_the_card() -> None:
    state = {"last_intent": "deeper", "last_dropped_check_reason": "intent_deeper"}
    reply = learner_reply_after_drop(
        "Pairing means the bell comes with the food. Try the card.",
        state,
        SPEC,
    )
    assert "Try the card" not in reply
    assert "Pairing means the bell comes with the food." in reply

    only_card = learner_reply_after_drop("Try the card.", {"last_intent": "deeper", "last_dropped_check_reason": "intent_deeper"}, SPEC)
    assert "card" not in only_card.casefold()
    assert "sentence" in only_card.casefold()


def _mark_stuck(session_id: str) -> None:
    _turn(session_id, "I am not sure how the bell works yet.", "stuck-note", item_id="g1")
    _decide(
        session_id,
        "stuck-note",
        "We can look at the bell together.",
        {"reply": "We can look at the bell together.", "revealed_item_ids": ["g1"], "seen": {}},
    )
    held = _turn(session_id, "The bell is still confusing.", "stuck-hold", item_id="g1")
    assert "Stuck on:" in _remember(held["system_prompt"])
    assert "Do not open a new same-layer quiz." in held["system_prompt"]
    _decide(session_id, "stuck-hold", "Let us stay with the bell.", {"reply": "Let us stay with the bell.", "seen": {}})


def test_basic_check_tap_opens_while_stuck_walkthrough_hides_missing_card_and_right_answer_clears() -> None:
    _wipe_zz()
    storm = _storm()
    assert storm.is_test is False
    _clear_progress(storm.id)
    _wipe_memory(storm.id)
    course_id, node_id = _ready("zz-basic-check")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _mark_stuck(session_id)

        tutor_turn = _turn(session_id, "Tell me a little more about the bell.", "stuck-tutor", item_id="g1")
        assert "Do not open a new same-layer quiz." in tutor_turn["system_prompt"]
        refused = _decide(
            session_id,
            "stuck-tutor",
            "Here is another quiz.",
            {
                "reply": "Here is another quiz.",
                "quick_check": _check("g1", "recall", "What does the bell mean after the pairing?", "The conditioned stimulus"),
            },
        )
        assert refused["items"].get("open_check") in (None, {})
        assert refused["reply"] == "Let us look at that idea another way first. A new quiz can wait."
        rows = {row["name"]: row["value"] for row in client.get("/kc/tutor/variables", params={"session_id": session_id}).json()["variables"]}
        assert rows["last_dropped_check_reason"] == "stuck_needs_help"

        asked = _turn(
            session_id,
            "Test me with a Basic challenge on naming the bell.",
            "stuck-check",
            intent="check",
            item_id="g1",
            depth="basic",
        )
        assert "Attach the requested quick check" in asked["system_prompt"]
        assert "Do not open a new same-layer quiz." not in asked["system_prompt"]
        preview = client.post(
            f"/kc/tutor/sessions/{session_id}/quick-check/preview",
            json={
                "reply": "Here is a Basic check.",
                "quick_check": _check("g1", "recall", "After the pairing, what is the bell called now?", "The conditioned stimulus"),
            },
        )
        assert preview.status_code == 200, preview.text
        assert preview.json()["kept"] is True
        opened = _decide(
            session_id,
            "stuck-check",
            "Here is a Basic check.",
            {
                "reply": "Here is a Basic check.",
                "quick_check": _check("g1", "recall", "After the pairing, what is the bell called now?", "The conditioned stimulus"),
            },
        )
        check = opened["items"]["open_check"]
        assert check["question"] == "After the pairing, what is the bell called now?"
        wrong = 1 if check["options"][0] == "The conditioned stimulus" else 0
        missed = _turn(
            session_id,
            check["options"][wrong],
            "stuck-miss",
            check_id=check["id"],
            choice_index=wrong,
            sureness="guessing",
        )
        assert missed["items"]["last_check"]["correct"] is False
        _decide(session_id, "stuck-miss", "That pick was not right.", {"reply": "That pick was not right.", "seen": {}})
        still_stuck = [item for item in _lesson_items(session_id) if item.get("kind") == "stuck" and item.get("status") == "active"]
        assert still_stuck

        retry = _turn(
            session_id,
            "Test me with a Basic challenge on naming the bell.",
            "stuck-retry",
            intent="check",
            item_id="g1",
            depth="basic",
        )
        assert "Attach the requested quick check" in retry["system_prompt"]
        reopened = _decide(
            session_id,
            "stuck-retry",
            "Here is another Basic check.",
            {
                "reply": "Here is another Basic check.",
                "quick_check": _check("g1", "recall", "Which name fits the bell after it is paired?", "The conditioned stimulus"),
            },
        )
        check = reopened["items"]["open_check"]
        picked = check["options"].index("The conditioned stimulus")
        answered = _turn(
            session_id,
            "The conditioned stimulus",
            "stuck-right",
            check_id=check["id"],
            choice_index=picked,
            sureness="pretty_sure",
        )
        assert answered["items"]["last_check"]["correct"] is True
        _decide(session_id, "stuck-right", "That pick was right.", {"reply": "That pick was right.", "seen": {}})
        stuck = [item for item in _lesson_items(session_id) if item.get("kind") == "stuck" and item.get("status") == "active"]
        assert stuck == []
        cleared_prompt = client.get(f"/kc/tutor/sessions/{session_id}/prompt").json()["system_prompt"]
        assert "Stuck on:" not in _remember(cleared_prompt)
        db = SessionLocal()
        try:
            session = db.get(KcSession, UUID(session_id))
            state = session.item_state if isinstance(session.item_state, dict) else {}
            assert not state.get("memory_stuck_now")
        finally:
            db.close()

        after = _turn(session_id, "Keep going with pairing.", "after-clear", item_id="g2")
        assert "Stuck on:" not in _remember(after["system_prompt"])
        later = _decide(
            session_id,
            "after-clear",
            "Here is a check on pairing.",
            {
                "reply": "Here is a check on pairing.",
                "quick_check": _check("g2", "recall", "What has to happen for the bell to start meaning food?", "The bell is paired with food"),
            },
        )
        assert later["items"]["open_check"]["question"] == "What has to happen for the bell to start meaning food?"
    finally:
        _wipe_memory(storm.id)
        _wipe_zz()


def test_walkthrough_reply_drops_try_the_card_when_no_card_opens() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    _wipe_memory(storm.id)
    course_id, node_id = _ready("zz-basic-walk")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        turned = _turn(
            session_id,
            "Help me get deeper on the bell.",
            "walk-1",
            intent="deeper",
            item_id="g1",
        )
        assert "do not tell the learner to try a card" in turned["system_prompt"].casefold()
        preview = client.post(
            f"/kc/tutor/sessions/{session_id}/quick-check/preview",
            json={
                "reply": "The bell becomes a signal after pairing. Try the card.",
                "quick_check": _check("g1", "recall", "Why does the bell start to mean food?", "It was paired with food"),
            },
        )
        assert preview.status_code == 200, preview.text
        assert preview.json()["kept"] is False
        assert preview.json()["reason"] == "intent_deeper"
        assert "Try the card" not in preview.json()["reply"]
        bare_preview = client.post(
            f"/kc/tutor/sessions/{session_id}/quick-check/preview",
            json={
                "reply": "Pairing is how the bell starts to matter. Try the card.",
                "quick_check": {"present": False},
            },
        )
        assert bare_preview.status_code == 200, bare_preview.text
        assert "Try the card" not in bare_preview.json()["reply"]
        dropped = _decide(
            session_id,
            "walk-1",
            "The bell becomes a signal after pairing. Try the card.",
            {
                "reply": "The bell becomes a signal after pairing. Try the card.",
                "quick_check": _check("g1", "recall", "Why does the bell start to mean food?", "It was paired with food"),
            },
        )
        assert dropped["items"].get("open_check") in (None, {})
        assert "Try the card" not in dropped["reply"]
        assert "The bell becomes a signal after pairing." in dropped["reply"]
        rows = {row["name"]: row["value"] for row in client.get("/kc/tutor/variables", params={"session_id": session_id}).json()["variables"]}
        assert rows["last_dropped_check_reason"] == "intent_deeper"

        _turn(session_id, "Help me get deeper on pairing.", "walk-2", intent="deeper", item_id="g2")
        bare = _decide(
            session_id,
            "walk-2",
            "Pairing is how the bell starts to matter. Try the card.",
            {"reply": "Pairing is how the bell starts to matter. Try the card.", "quick_check": {"present": False}},
        )
        assert bare["items"].get("open_check") in (None, {})
        assert "Try the card" not in bare["reply"]
        assert "Pairing is how the bell starts to matter." in bare["reply"]
    finally:
        _wipe_memory(storm.id)
        _wipe_zz()
