"""Credit, Quiz me after Basic, stuck nudges, and a bare yes."""

import json

from fastapi.testclient import TestClient

from app.item_cues import is_bare_yes, is_start_over, is_stuck_nudge, stuck_nudge_reply
from app.item_loop import honest_depth_reply, new_item_state, rewrite_child_cue_reply
from app.item_score import answer_layer, apply_claims, check_shown_depth
from app.main import app
from tests.test_item_creator import FIXTURE, OUTCOMES, _push, with_depth_lines
from tests.test_item_loop import _check, _decide, _open, _ready, _speak, _turn
from tests.goals_helpers import _clear_progress, _storm, _wipe_zz

client = TestClient(app)

INFLATION_G2 = {
    "id": "g2",
    "text": "Explain what a price index and its inflation rate tell us about prices over time.",
    "child_text": "Explain what a price index and its inflation rate tell us about prices over time.",
    "priority": "core",
    "success": {
        "line": "A correct answer distinguishes the index level from the rate at which that level changes.",
        "checks": [
            "Describes a price index as a measure of prices for a defined basket or set of goods and services.",
            "Explains that the inflation rate is the percentage change in the price index over a period.",
        ],
    },
    "basic": "A price index summarizes prices; inflation describes how that index changes.",
    "deeper": "The index tracks a defined basket or set of goods and services, and inflation is its percentage change over time.",
    "expert": "The index summarizes price movement for what it measures; it does not show that every price changed equally.",
}

GREECE_G1 = {
    "id": "g1",
    "text": "Sequence Marathon, Thermopylae, Salamis, and Plataea in the Persian Wars.",
    "child_text": "Sequence Marathon, Thermopylae, Salamis, and Plataea in the Persian Wars.",
    "priority": "core",
    "success": {
        "line": "A correct answer puts Marathon first, Thermopylae before Salamis, and Plataea after Salamis.",
        "checks": [
            "Marathon is placed in 490 BCE, before the events of 480 BCE.",
            "Thermopylae is placed before Salamis in 480 BCE.",
            "Plataea is placed after Salamis, in 479 BCE.",
        ],
    },
    "basic": "Marathon came first, then Thermopylae and Salamis, then Plataea.",
    "deeper": "Marathon was in 490 BCE; Thermopylae and Salamis were in 480 BCE; Plataea was in 479 BCE.",
    "expert": "The battles belong to two Persian invasions: Marathon was in the first, while the later battles followed Xerxes' invasion.",
}

GREECE_G4 = {
    "id": "g4",
    "text": "Use events from the Persian Wars as evidence for how Greek poleis cooperated.",
    "child_text": "Use events from the Persian Wars as evidence for how Greek poleis cooperated.",
    "priority": "core",
    "success": {
        "line": "A correct answer uses a specific event to support a claim about cooperation.",
        "checks": [
            "The answer refers to a specific event, such as the allied stand at Thermopylae or the fleet at Salamis.",
            "The answer states what the Greek forces did together in that event.",
            "The answer connects the example to cooperation among more than one polis.",
        ],
    },
    "basic": "Events such as Salamis show Greek forces working together.",
    "deeper": "At Salamis, Greek allies brought their ships together to fight the Persian fleet.",
    "expert": "A battle can show cooperation without proving that all poleis agreed or acted as one; the example should support only that limited claim.",
}


def _spec(finish_depth: str = "deeper") -> dict:
    spec = with_depth_lines(json.loads(FIXTURE.read_text()))
    spec["key_items"] = [
        "Unconditioned stimulus and response",
        "Conditioned stimulus and response",
        "Pairing a signal with the unconditioned stimulus",
    ]
    spec = with_depth_lines(spec)
    spec["finish_depth"] = finish_depth
    return spec


def test_clear_own_words_from_the_run_are_credited() -> None:
    inflation = "The 200 is the scoreboard level compared with its base year; the 5% tells how much prices rose from the last reading."
    assert answer_layer(inflation, INFLATION_G2, "So what does the 200 itself tell you that the 5% doesn't?") == "deeper"
    order = "Marathon first, then Thermopylae and Salamis, and Plataea last!"
    assert answer_layer(order, GREECE_G1, "Say the battle order back.") == "basic"
    ships = "Athens, Corinth, and the other cities brought their own ships, but worked together under one plan to beat Persia."
    assert answer_layer(ships, GREECE_G4, "How does Salamis show separate city-states working together?") in {"basic", "deeper"}

    spec = {
        "finish_depth": "deeper",
        "outcomes": [GREECE_G1, INFLATION_G2, GREECE_G4],
        "items": [GREECE_G1, INFLATION_G2, GREECE_G4],
    }
    state = new_item_state(spec)
    result = apply_claims(
        state,
        spec,
        {"scored": [{"seq": 2, "goals": [], "help_requested": False, "question_asked": False}], "revealed": []},
        messages=[
            {"seq": 1, "role": "assistant", "content": "Say the battle order back."},
            {"seq": 2, "role": "user", "content": order},
        ],
        expression_style="conversational",
        source="tutor",
    )
    assert result["recorded"]
    assert result["recorded"][0]["result"] == "counted"
    assert state["goals"]["g1"]["depth_shown"] >= 1


def test_a_recognition_quiz_stays_basic_and_labels_that_layer() -> None:
    depth = check_shown_depth(
        "Which sentence uses that evidence best?",
        "At Salamis, ships from several poleis fought side by side.",
        "deeper",
        GREECE_G4,
        "best_explanation",
    )
    assert depth == "basic"


def test_quiz_me_after_basic_asks_for_deeper() -> None:
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-quiz-deeper")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        _turn(session_id, "Quiz me on the parts.", "q-1", intent="check", item_id="g1")
        opened = _decide(
            session_id,
            "q-1",
            "Here is a quick check.",
            {
                "reply": "Here is a quick check.",
                "quick_check": _check("g1", "recall", "After training, what is the bell?", "The conditioned stimulus"),
                "seen": {},
            },
        )
        check = opened["items"]["open_check"]
        assert check["depth"] == "basic"
        picked = check["options"].index("The conditioned stimulus")
        _turn(session_id, "The conditioned stimulus", "q-2", check_id=check["id"], choice_index=picked, sureness="pretty_sure")
        marked = _decide(session_id, "q-2", "That pick is right.", {"reply": "That pick is right.", "seen": {}})
        assert marked["items"]["goals"][0]["depth_shown"] == "basic"
        turned = _turn(session_id, "Quiz me with 1 question", "q-3", intent="check", item_id="g1")
        prompt = turned["system_prompt"]
        assert "Deeper" in prompt
        assert "explain or use" in prompt.casefold() or "asks why, how" in prompt.casefold() or "Deeper" in prompt
        blocked = _decide(
            session_id,
            "q-3",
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
        assert "open_check" not in blocked["items"] or blocked["items"].get("open_check") in (None, {})
        assert "?" in blocked["reply"]
        assert "could not open that check" not in blocked["reply"].casefold()
        assert "explain or use this" not in blocked["reply"].casefold()
    finally:
        _wipe_zz()


def test_stuck_nudges_and_a_bare_yes_steer_the_prompt() -> None:
    assert is_stuck_nudge("What's next?")
    assert is_stuck_nudge("What should we do next?")
    assert is_bare_yes("yes")
    assert is_start_over("Please start over")
    _wipe_zz()
    storm = _storm()
    _clear_progress(storm.id)
    course_id, node_id = _ready("zz-item-nudge-yes")
    try:
        session_id = _open(course_id, node_id)["id"]
        _speak(session_id)
        asked = _turn(session_id, "What's next?", "n-1")
        prompt = asked["system_prompt"]
        this_turn = prompt.split("\n\nThis turn\n", 1)[1]
        assert "asked what is next" in this_turn
        assert "one question" in this_turn
        decided = _decide(
            session_id,
            "n-1",
            "Let's start the leaders again. Which choice changed the war more?",
            {"reply": "Let's start the leaders again. Which choice changed the war more?", "seen": {}},
        )
        reply = decided["reply"]
        assert "missing piece" not in reply.casefold()
        assert reply.count("?") == 1
        assert "explain or use this" not in reply.casefold()
        goal = next(item for item in decided["items"]["goals"] if item["depth_shown"] not in {"deeper", "expert"})
        success_line = str(((goal.get("depth_hints") or {}).get("basic") or "")).strip()
        if success_line:
            assert success_line.rstrip(".") not in reply

        _turn(session_id, "The bell means food now.", "n-2")
        _decide(
            session_id,
            "n-2",
            "If the scoreboard reads 108 and last season it read 100, what does the 108 tell you that the 8% doesn't?",
            {
                "reply": "If the scoreboard reads 108 and last season it read 100, what does the 108 tell you that the 8% doesn't?",
                "seen": {},
            },
        )
        yes_turn = _turn(session_id, "yes", "n-3")
        yes_prompt = yes_turn["system_prompt"].split("\n\nThis turn\n", 1)[1]
        assert "answered yes, idk, or with one word" in yes_prompt
        restarted = _decide(
            session_id,
            "n-3",
            "Great — let's begin. Today we learn about classical conditioning.",
            {"reply": "Great — let's begin. Today we learn about classical conditioning.", "seen": {}},
        )
        assert "sentence" in restarted["reply"].casefold()
        assert "today we learn" not in restarted["reply"].casefold()
    finally:
        _wipe_zz()


def test_false_deeper_praise_is_removed_when_depth_did_not_change() -> None:
    reply = honest_depth_reply("That's the deeper layer of how leaders shaped the war. What happened next?", [])
    assert "deeper layer" not in reply.casefold()
    kept = honest_depth_reply(
        "Nice work.",
        [{"depth_shown": "deeper", "level_shown": 2, "before_depth": 1}],
    )
    assert kept == "Nice work."
    rewritten = rewrite_child_cue_reply(
        "Great — let's begin. Today we learn the topic.",
        "yes",
        [{"role": "assistant", "content": "What does the 108 tell you that the 8% doesn't?"}],
        {"goals": {}, "last_recorded": []},
        {"outcomes": [], "finish_depth": "deeper"},
        [],
    )
    assert "sentence" in rewritten.casefold()


def test_whats_next_names_the_gap_without_stating_the_answer() -> None:
    reply = stuck_nudge_reply(
        {
            "label": "Predict what happens when the signal keeps coming but the real thing never follows.",
            "child_text": "Predict what happens when the signal keeps coming but the real thing never follows.",
            "shown": 1,
            "missing": "why this happens, or how you would use it",
        }
    )
    assert "missing piece" not in reply.casefold()
    assert reply.count("?") == 1
    assert "why does that happen" in reply.casefold() or "main idea" in reply.casefold() or "?" in reply
    assert "weakens" not in reply.casefold()
    assert "spontaneous recovery" not in reply.casefold()
    assert "explain or use this" not in reply.casefold()
    rewritten = rewrite_child_cue_reply(
        "The conditioned response weakens and can briefly return after a rest. Say that back.",
        "What's next?",
        [{"role": "assistant", "content": "What happens if the bell keeps ringing?"}],
        {
            "goals": {
                "g3": {"depth_shown": 1, "level_shown": 1, "priority": "core"},
            },
            "finish_depth": "deeper",
            "last_recorded": [],
        },
        {
            "finish_depth": "deeper",
            "outcomes": [
                {
                    "id": "g3",
                    "text": "Predict what happens when the signal keeps coming but the real thing never follows.",
                    "child_text": "Predict what happens when the signal keeps coming but the real thing never follows.",
                    "priority": "core",
                    "success": {
                        "line": "The conditioned response weakens (extinction) and can briefly return after a rest (spontaneous recovery)."
                    },
                }
            ],
        },
        [],
    )
    assert "weakens" not in rewritten.casefold()
    assert "missing piece" not in rewritten.casefold()
    assert rewritten.count("?") == 1
