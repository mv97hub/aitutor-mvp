"""Age-18 rerun recommendations 1 through 5."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.harness import LOOP_STALE_SECONDS, mark_stale_run
from app.harness_checks import stuck_question_ready
from app.item_cues import stuck_nudge_reply
from app.item_loop import new_item_state, rewrite_child_cue_reply
from app.item_score import answer_layer, apply_claims, mark_check, recompute, verdict
from app.main import app
from tests.test_item_loop import _check, _decide, _open, _ready, _speak, _turn
from tests.goals_helpers import _clear_progress, _storm, _wipe_zz
from tests.test_tutor_credit_quiz_fixes import GREECE_G1, GREECE_G4, INFLATION_G2

client = TestClient(app)

INFLATION_G1 = {
    "id": "g1",
    "text": "Calculate the inflation rate from price-index values for two periods.",
    "child_text": "Calculate the inflation rate from price-index values for two periods.",
    "priority": "core",
    "success": {
        "line": "A correct answer finds the percent change from the earlier index.",
        "checks": ["Uses the earlier index as the base.", "Reports the change as a percent."],
    },
    "basic": "The inflation rate is the percent change in the index.",
    "deeper": "From 120 to 126 the change is 6, and 6 divided by 120 is 5%.",
    "expert": "The same point rise is a smaller percent when the starting index is higher.",
}

INFLATION_G3 = {
    "id": "g3",
    "text": "Compare a change in nominal income with inflation to judge whether purchasing power rose, fell, or stayed about the same.",
    "child_text": "Compare a change in nominal income with inflation to judge whether purchasing power rose, fell, or stayed about the same.",
    "priority": "core",
    "success": {
        "line": "A correct answer compares the pay change with the price change.",
        "checks": ["Names the income change.", "Names the price change.", "Judges purchasing power."],
    },
    "basic": "If prices rise faster than pay, money buys less.",
    "deeper": "Pay rose 3% and prices rose 5%, so purchasing power fell.",
    "expert": "A raise can still lose buying power when prices rise faster.",
}


def _inflation_spec() -> dict:
    return {
        "finish_depth": "deeper",
        "outcomes": [INFLATION_G1, INFLATION_G2, INFLATION_G3],
        "items": [INFLATION_G1, INFLATION_G2, INFLATION_G3],
    }


def test_wrong_inflation_sentence_does_not_close_known() -> None:
    spec = _inflation_spec()
    state = new_item_state(spec)
    wrong = "The index tracks how many goods people buy, and inflation is when prices go down over time."
    assert answer_layer(wrong, INFLATION_G1) == ""
    assert answer_layer(wrong, INFLATION_G2) == ""
    apply_claims(
        state,
        spec,
        {
            "scored": [{
                "seq": 2,
                "goals": [
                    {"item_id": "g1", "checks_met": [True, True], "own_words_met": True, "quote": "prices go down", "level": 2, "depth": "deeper"},
                    {"item_id": "g2", "checks_met": [True, True], "own_words_met": True, "quote": "how many goods", "level": 2, "depth": "deeper"},
                    {"item_id": "g3", "checks_met": [True, True, True], "own_words_met": True, "quote": "prices go down", "level": 2, "depth": "deeper"},
                ],
                "help_requested": False,
                "question_asked": False,
            }],
            "revealed": [],
        },
        messages=[
            {"seq": 1, "role": "assistant", "content": "What does the index tell you?"},
            {"seq": 2, "role": "user", "content": wrong},
        ],
        expression_style="conversational",
        source="tutor",
    )
    recompute(state)
    assert state["ready_to_close"] is False
    assert verdict(state) is None
    assert all(int(state["goals"][goal]["depth_shown"] or 0) < 2 for goal in ("g1", "g2", "g3"))


def test_one_opening_sentence_does_not_finish_inflation() -> None:
    opening = "I think if the price index goes up, money buys less. Could you show me a simple example?"
    assert answer_layer(opening, INFLATION_G1) == ""
    assert answer_layer(opening, INFLATION_G2) != "deeper"
    assert answer_layer(opening, INFLATION_G3) == "basic"
    spec = _inflation_spec()
    state = new_item_state(spec)
    apply_claims(
        state,
        spec,
        {
            "scored": [{
                "seq": 2,
                "goals": [
                    {"item_id": "g1", "checks_met": [True, True], "own_words_met": True, "quote": "price index", "level": 2, "depth": "deeper"},
                    {"item_id": "g2", "checks_met": [True, True], "own_words_met": True, "quote": "price index", "level": 2, "depth": "deeper"},
                    {"item_id": "g3", "checks_met": [True, True, True], "own_words_met": True, "quote": "money buys less", "level": 2, "depth": "deeper"},
                ],
                "help_requested": False,
                "question_asked": True,
            }],
            "revealed": [],
        },
        messages=[
            {"seq": 1, "role": "assistant", "content": "How can a price index show whether money buys more or less?"},
            {"seq": 2, "role": "user", "content": opening},
        ],
        expression_style="conversational",
        source="tutor",
    )
    recompute(state)
    assert state["ready_to_close"] is False
    assert int(state["goals"]["g1"]["depth_shown"] or 0) < 2


def test_a_quiz_pick_does_not_close_a_deeper_lesson() -> None:
    spec = {"finish_depth": "deeper", "outcomes": [GREECE_G4], "items": [GREECE_G4]}
    state = new_item_state(spec)
    state["checks"]["chk_1"] = {
        "item_ids": ["g4"],
        "purpose": "best_explanation",
        "depth": "deeper",
        "options": [
            "At Salamis, ships from several poleis fought together as an allied fleet, though each polis kept its own interests.",
            "The poleis became one country.",
            "Only Athens fought.",
        ],
        "key_index": 0,
        "answered_seq": None,
    }
    state["open_check_id"] = "chk_1"
    mark_check(state, "chk_1", 0, "certain", 4)
    recompute(state)
    assert state["goals"]["g4"]["depth_shown"] == 1
    assert str((state["goals"]["g4"].get("evidence") or {}).get("own_words") or "none") == "none"
    assert state["ready_to_close"] is False
    assert verdict(state) is None


def test_clear_salamis_sentences_raise_evidence_and_a_thin_line_does_not() -> None:
    child1 = "Many poleis joined forces at Salamis, but they stayed separate communities."
    child4 = "Ships from different city-states teamed up to fight Persia at Salamis, even though they still had their own leaders."
    child5 = "They brought their own ships and crews, but fought together as one fleet. Each polis kept its own ships."
    child6 = "Themistocles didn't win alone; other poleis brought ships too."
    asked = "How does Salamis show separate city-states working together?"
    assert answer_layer(child1, GREECE_G4, asked) == "deeper"
    assert answer_layer(child4, GREECE_G4, asked) == "deeper"
    assert answer_layer(child5, GREECE_G4, asked) == "deeper"
    assert answer_layer(child6, GREECE_G4, "Which event would you point to?") == ""
    spec = {"finish_depth": "deeper", "outcomes": [GREECE_G4], "items": [GREECE_G4]}
    state = new_item_state(spec)
    apply_claims(
        state,
        spec,
        {"scored": [{"seq": 2, "goals": [], "help_requested": False, "question_asked": False}], "revealed": []},
        messages=[
            {"seq": 1, "role": "assistant", "content": asked},
            {"seq": 2, "role": "user", "content": child1},
        ],
        expression_style="conversational",
        source="tutor",
    )
    assert state["goals"]["g4"]["depth_shown"] >= 2


def test_whats_next_asks_the_missing_sequence_piece() -> None:
    reply = stuck_nudge_reply(
        {
            "id": "g1",
            "label": GREECE_G1["text"],
            "child_text": GREECE_G1["child_text"],
            "shown": 1,
            "goal": GREECE_G1,
        }
    )
    assert "missing piece" not in reply.casefold()
    assert "why does that happen?" not in reply.casefold()
    assert "490" in reply or "invasion" in reply.casefold() or "year" in reply.casefold()
    rewritten = rewrite_child_cue_reply(
        "One goal is still open: Sequence Marathon, Thermopylae, Salamis, and Plataea in the Persian Wars. The missing piece is why this happens, or how you would use it. Why does that happen?",
        "What's next?",
        [{"role": "assistant", "content": "Say the order."}],
        {
            "goals": {"g1": {"depth_shown": 1, "level_shown": 1, "priority": "core"}},
            "finish_depth": "deeper",
            "last_recorded": [],
        },
        {"finish_depth": "deeper", "outcomes": [GREECE_G1]},
        [],
    )
    assert "why does that happen?" not in rewritten.casefold()
    assert "year" in rewritten.casefold() or "invasion" in rewritten.casefold()
    assert stuck_question_ready(rewritten) is True
    assert stuck_question_ready("The missing piece is why this happens. Why does that happen?") is False
    assert stuck_question_ready("What should we do next?") is False


def test_repeat_quiz_me_asks_for_a_sentence() -> None:
    first = rewrite_child_cue_reply(
        "In your own words, explain or use this: Marathon was in 490 BCE.",
        "Quiz me",
        [{"role": "assistant", "content": "That pick is right."}],
        {
            "goals": {"g1": {"depth_shown": 1, "level_shown": 1, "priority": "core"}},
            "finish_depth": "deeper",
            "last_intent": "check",
            "last_item_ids": ["g1"],
            "last_recorded": [],
        },
        {"finish_depth": "deeper", "outcomes": [GREECE_G1]},
        [],
    )
    assert "?" in first
    assert "could not open that check" not in first.casefold()
    assert "explain or use this" not in first.casefold()
    second = rewrite_child_cue_reply(
        "In your own words, explain or use this: Marathon was in 490 BCE.",
        "Quiz me",
        [{"role": "assistant", "content": first}],
        {
            "goals": {"g1": {"depth_shown": 1, "level_shown": 1, "priority": "core"}},
            "finish_depth": "deeper",
            "last_intent": "check",
            "last_item_ids": ["g1"],
            "last_recorded": [],
        },
        {"finish_depth": "deeper", "outcomes": [GREECE_G1]},
        [],
    )
    assert "not another quiz" not in second.casefold()
    assert "need a sentence from you" not in second.casefold()
    assert second == first or "?" in second


def test_quiz_me_after_basic_scores_the_own_words_sentence() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-own-words-score")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me on the parts.", "ow-1", intent="check", item_id="g1")
        opened = _decide(
            session_id,
            "ow-1",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus"),
                "seen": {},
            },
        )
        check = opened["items"]["open_check"]
        picked = check["options"].index("The conditioned stimulus")
        _turn(session_id, "The conditioned stimulus", "ow-2", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
        _decide(session_id, "ow-2", "That pick is right.", {"reply": "That pick is right.", "seen": {}})
        _turn(session_id, "Quiz me with 1 question", "ow-3", intent="check", item_id="g1")
        asked = _decide(
            session_id,
            "ow-3",
            "Here is another check. Which sentence is best?",
            {
                "reply": "Here is another check. Which sentence is best?",
                "quick_check": {
                    **_check("g1", "recall", "Which sentence names the conditioned stimulus?", "The conditioned stimulus"),
                    "depth": "deeper",
                },
                "seen": {},
            },
        )
        assert "open_check" not in asked["items"] or asked["items"].get("open_check") in (None, {})
        assert "?" in asked["reply"]
        assert "could not open that check" not in asked["reply"].casefold()
        assert "explain or use this" not in asked["reply"].casefold()
        _turn(session_id, "Quiz me with 1 question", "ow-4", intent="check", item_id="g1")
        again = _decide(
            session_id,
            "ow-4",
            "In your own words, explain or use this: the bell.",
            {"reply": "In your own words, explain or use this: the bell.", "seen": {}},
        )
        assert "not another quiz" not in again["reply"].casefold()
        assert "need a sentence from you" not in again["reply"].casefold()
        assert "own words" in again["reply"].casefold() or "sentence" in again["reply"].casefold() or "?" in again["reply"]
        sentence = "The food is the unconditioned stimulus because it causes watering with no learning, and the bell becomes the conditioned stimulus after pairing until the watering happens to the bell alone."
        _turn(session_id, sentence, "ow-5")
        scored = _decide(
            session_id,
            "ow-5",
            "That uses the pairing.",
            {
                "reply": "That uses the pairing.",
                "seen": {
                    "goals": [{
                        "item_id": "g1",
                        "checks_met": [True, True],
                        "own_words_met": True,
                        "quote": "conditioned stimulus",
                        "misconception_id": "",
                        "level": 2,
                        "depth": "deeper",
                    }]
                },
            },
        )
        g1 = next(goal for goal in scored["items"]["goals"] if goal["id"] == "g1")
        assert g1["depth_shown"] == "deeper"
    finally:
        _wipe_zz()


def test_a_silent_running_loop_is_marked_stalled() -> None:
    class Run:
        def __init__(self) -> None:
            self.status = "running"
            self.totals = {"loop_heartbeat_at": (datetime.now(timezone.utc) - timedelta(seconds=LOOP_STALE_SECONDS + 5)).isoformat()}
            self.updated_at = datetime.now(timezone.utc) - timedelta(seconds=LOOP_STALE_SECONDS + 5)
            self.id = "run"

    class FakeDb:
        def scalar(self, _query):
            return 2

        def flush(self) -> None:
            return None

    run = Run()
    marked = mark_stale_run(FakeDb(), run)  # type: ignore[arg-type]
    assert marked.status == "stalled"
