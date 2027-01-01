"""DeepSeek age-17 recommendations: drop the extra lesson and harness layers."""

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.harness import drop_pending_turn, prepare_harness_turn
from app.item_cues import is_hint_request, is_side_question, unfinished_goal_for_nudge
from app.item_loop import new_item_state, rewrite_child_cue_reply
from app.item_score import apply_claims
from app.main import app
from app.models import HarnessChat, HarnessRun, KcSession, KcTurnReceipt
from app.turn_receipt import claim_speech
from tests.goals_helpers import _clear_progress, _storm, _wipe_zz
from tests.test_item_loop import _decide, _open, _ready, _speak, _turn
from tests.test_quiz_refusal_whats_next import WW1_G1, WW1_G2, WW1_G3, _ww1_spec, _ww1_state

client = TestClient(app)

PHILLIPS = {
    "id": "g1",
    "text": "Explain how a change in expected inflation shifts the short-run Phillips curve.",
    "child_text": "Explain how a change in expected inflation shifts the short-run Phillips curve.",
    "priority": "core",
    "basic": "A change in expected inflation shifts the short-run Phillips curve.",
    "deeper": "Higher expected inflation shifts the short-run Phillips curve up, so the same unemployment comes with higher inflation.",
}

MAP_GOAL = {
    "id": "g3",
    "text": "Use a pre-1914 map and its political labels to explain how one example of nationalism could strengthen a state or encourage separatism.",
    "child_text": "Use a pre-1914 map and its political labels to explain how one example of nationalism could strengthen a state or encourage separatism.",
    "priority": "core",
    "basic": "A pre-1914 map can show one case where national identity either held a state together or pushed people to break away.",
    "deeper": "The map labels show where a people, a state, and a border did not match, and that mismatch can feed unity or separatism.",
}


def test_readable_sentence_is_not_answered_with_say_that_again() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-say-again")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        sentence = "The bell means dinner is coming soon, because pairing taught the dog that sound."
        _turn(session_id, sentence, "say-1")
        decided = _decide(session_id, "say-1", "", {"reply": ""}, reply_unreadable=True)
        assert decided["reply"] != "Say that again?"
        assert "say that again" not in decided["reply"].casefold()
        assert "?" in decided["reply"]
        rewritten = rewrite_child_cue_reply(
            "Say that again?",
            sentence,
            [{"role": "assistant", "content": "What does the bell mean after training?"}],
            {"goals": {"g1": {"depth_shown": 0, "level_shown": 0, "priority": "core"}}, "finish_depth": "deeper", "last_recorded": []},
            {"finish_depth": "deeper", "outcomes": [{"id": "g1", "text": "Name the conditioned stimulus.", "child_text": "Name the conditioned stimulus.", "priority": "core"}]},
            [],
        )
        assert rewritten != "Say that again?"
        assert "?" in rewritten
    finally:
        _wipe_zz()


def test_unreadable_student_line_hears_the_same_question_in_shorter_words() -> None:
    rewritten = rewrite_child_cue_reply(
        "Say that again?",
        "...",
        [{"role": "assistant", "content": "If the bell keeps ringing and no food comes, what happens to the watering?"}],
        {"goals": {}, "last_recorded": []},
        {"outcomes": [], "finish_depth": "deeper"},
        [],
    )
    assert "watering" in rewritten.casefold() or rewritten.endswith("?")
    assert rewritten != "Say that again?"


def test_second_quiz_me_hears_the_same_follow_up() -> None:
    follow_up = "If that shared story had been weaker, what might have happened to support for unity?"
    state = {
        "goals": {"g1": {"depth_shown": 2, "level_shown": 2, "priority": "core"}},
        "finish_depth": "deeper",
        "last_intent": "check",
        "last_item_ids": ["g1"],
        "last_recorded": [],
    }
    first = rewrite_child_cue_reply(
        "Here is another check.",
        "Quiz me",
        [{"role": "assistant", "content": f"Right. {follow_up}"}],
        state,
        _ww1_spec(),
        [],
    )
    second = rewrite_child_cue_reply(
        "In your own words, explain or use this: Language, culture, and a shared past.",
        "Quiz me",
        [{"role": "assistant", "content": first}],
        state,
        _ww1_spec(),
        [],
    )
    assert first == follow_up
    assert second == follow_up
    assert "could not open that check" not in second.casefold()
    assert "explain or use this" not in second.casefold()


def test_whats_next_closes_when_the_idea_is_already_on_the_page() -> None:
    spec = {"finish_depth": "deeper", "outcomes": [WW1_G1, WW1_G2, WW1_G3], "items": [WW1_G1, WW1_G2, WW1_G3]}
    state = {
        "goals": {
            "g1": {"depth_shown": 2, "level_shown": 2, "priority": "core"},
            "g2": {"depth_shown": 2, "level_shown": 2, "priority": "core"},
            "g3": {"depth_shown": 1, "level_shown": 1, "priority": "core"},
        },
        "finish_depth": "deeper",
        "last_item_ids": ["g3"],
        "last_recorded": [],
        "checks": {},
    }
    messages = [
        {"seq": 1, "role": "assistant", "content": "What does the map show about loyalty?"},
        {"seq": 2, "role": "user", "content": "They feel loyal to ther own people."},
        {"seq": 3, "role": "assistant", "content": "You found the missing link. You can stop here."},
        {"seq": 4, "role": "user", "content": "It could lose land and powr!"},
        {"seq": 5, "role": "assistant", "content": "That's the whole map story."},
        {"seq": 6, "role": "user", "content": "What's next?"},
    ]
    unfinished = unfinished_goal_for_nudge(state, spec, messages)
    rewritten = rewrite_child_cue_reply("Let's keep going.", "What's next?", messages, state, spec, [])
    assert unfinished is None
    assert "you can stop here" in rewritten.casefold()
    assert "use a pre-1914 map" not in rewritten.casefold()
    assert "in one sentence, say that idea in your own words" not in rewritten.casefold()


def test_hint_and_side_question_do_not_mark_deeper() -> None:
    spec = {"finish_depth": "deeper", "outcomes": [PHILLIPS, MAP_GOAL], "items": [PHILLIPS, MAP_GOAL]}
    hint = "Can you give me a hint? I'm not sure how to use the map labels."
    side = "That spacecraft analogy made me wonder: how do satellites stay in orbit without constantly burning fuel?"
    assert is_hint_request(hint)
    assert is_side_question(side)
    for child, goal in ((hint, MAP_GOAL), (side, PHILLIPS)):
        state = new_item_state(spec)
        apply_claims(
            state,
            spec,
            {
                "scored": [
                    {
                        "seq": 2,
                        "goals": [
                            {
                                "item_id": goal["id"],
                                "checks_met": [True, True],
                                "own_words_met": True,
                                "quote": child[:40],
                                "level": 2,
                                "depth": "deeper",
                            }
                        ],
                        "help_requested": child == hint,
                        "question_asked": child == side,
                    }
                ],
                "revealed": [],
            },
            messages=[
                {"seq": 1, "role": "assistant", "content": "What does this goal ask?"},
                {"seq": 2, "role": "user", "content": child},
            ],
            expression_style="analytical",
            source="tutor",
        )
        shown = int((state.get("goals") or {}).get(goal["id"], {}).get("depth_shown") or 0)
        assert shown < 2
        assert state.get("ready_to_close") is not True


def test_requeued_opening_can_speak_when_no_student_turn_exists() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-requeue-opening")
    try:
        session_id = _open(course_id, node_id)["id"]
        first = client.post(
            f"/kc/tutor/sessions/{session_id}/speech",
            json={"phase": "claim", "turn_id": "open-1", "revision": 0, "content": ""},
        )
        assert first.status_code == 200, first.text
        assert first.json()["held"] is False
        held = client.post(
            f"/kc/tutor/sessions/{session_id}/speech",
            json={"phase": "claim", "turn_id": "open-2", "revision": 0, "content": ""},
        )
        assert held.status_code == 200, held.text
        assert held.json()["held"] is False
        spoken = client.post(
            f"/kc/tutor/sessions/{session_id}/speech",
            json={
                "turn_id": "open-2",
                "content": "Hello. How can a sound make a dog's mouth water?",
                "item_decision": {"suggestions": []},
            },
        )
        assert spoken.status_code == 200, spoken.text
        assert spoken.json()["needs_speech"] is False
    finally:
        _wipe_zz()


def test_failed_pending_turn_can_be_dropped() -> None:
    with SessionLocal() as db:
        code = uuid4().hex
        from app.models import KcGoal, KcNode, Student

        student = Student(slug=code, display_name="Test learner", is_test=True)
        goal, node = KcGoal(code=code, title="Test course"), KcNode(code=code, title="Test component")
        run = HarnessRun(status="running")
        db.add_all([student, goal, node, run])
        db.flush()
        session = KcSession(student_id=student.id, goal_id=goal.id, kc_id=node.id, revision=3)
        db.add(session)
        db.flush()
        chat = HarnessChat(run_id=run.id, session_id=session.id, status="running", claim_generation=1)
        db.add(chat)
        db.flush()
        turn_id = str(uuid4())
        submitted = {
            "seq": 1,
            "turn_id": turn_id,
            "revision": 3,
            "child_text": "What's next?",
            "intent": "nudge",
            "session_before": {"substep": "main"},
            "child_tokens": {},
            "dispatch_state": "prepared",
        }
        prepare_harness_turn(db, chat.id, {"seq": 1, "claim_generation": 1, "submission": submitted})
        dropped = drop_pending_turn(db, chat.id, UUID(turn_id), 1)
        db.commit()
        db.refresh(chat)
        assert dropped["dropped"] is True
        assert chat.pending_turn is None
        assert chat.status == "running"
        db.delete(chat)
        db.delete(run)
        db.delete(session)
        db.delete(node)
        db.delete(goal)
        db.delete(student)
        db.commit()


def test_stale_speech_claim_does_not_block_a_new_opening() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-stale-speech")
    db = SessionLocal()
    try:
        session_id = _open(course_id, node_id)["id"]
        session = db.get(KcSession, session_id)
        claimed = claim_speech(db, session, turn_id="stale-open", revision=int(session.revision or 0))
        assert claimed["held"] is False
        receipt = db.query(KcTurnReceipt).filter(KcTurnReceipt.session_id == session.id, KcTurnReceipt.route == "speech").one()
        receipt.created_at = datetime.now(timezone.utc) - timedelta(seconds=120)
        db.commit()
        again = client.post(
            f"/kc/tutor/sessions/{session_id}/speech",
            json={"phase": "claim", "turn_id": "fresh-open", "revision": 0, "content": ""},
        )
        assert again.status_code == 200, again.text
        assert again.json()["held"] is False
    finally:
        db.close()
        _wipe_zz()
