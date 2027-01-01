"""Lesson conversation removals: one question, thin answers, scoring, What's next, harness resume."""

from app.database import SessionLocal
from app.harness import resume_run
from app.harness_checks import stuck_question_ready
from app.item_cues import is_bare_yes, stuck_nudge_reply
from app.item_loop import new_item_state, rewrite_child_cue_reply
from app.item_score import answer_layer, apply_claims, recompute, verdict
from app.models import HarnessChat, HarnessRun
from tests.test_quiz_refusal_whats_next import WW1_G3
from tests.test_rerun_recs import INFLATION_G1
from tests.test_tutor_credit_quiz_fixes import INFLATION_G2

GDP_G1 = {
    "id": "g1",
    "text": "Explain what GDP measures.",
    "child_text": "Explain what GDP measures.",
    "priority": "core",
    "success": {
        "line": "A correct answer says GDP measures the market value of final goods and services produced in a country.",
        "checks": [
            "Names GDP as a measure of production.",
            "Limits the measure to final goods and services in a country.",
        ],
    },
    "basic": "GDP is the market value of final goods and services produced in a country in a given period.",
    "deeper": "GDP counts final goods and services made in the country, so resales and transfer payments are left out.",
}

GDP_G2 = {
    "id": "g2",
    "text": "Calculate GDP from a scenario using the expenditure approach.",
    "child_text": "Calculate GDP from a scenario using the expenditure approach.",
    "priority": "core",
    "success": {
        "line": "A correct answer adds consumption, investment, government spending, and net exports.",
        "checks": ["Adds the expenditure parts.", "Subtracts imports."],
    },
    "basic": "GDP adds consumption, investment, government spending, and net exports.",
    "deeper": "In the expenditure approach, GDP is C + I + G + (X − M).",
}

GREECE_WAR = {
    "id": "g2",
    "text": "Explain how the war changed from its opening in 431 BCE to Athens' surrender in 404 BCE.",
    "child_text": "Explain how the war changed from its opening in 431 BCE to Athens' surrender in 404 BCE.",
    "priority": "core",
    "basic": "The war began in 431 BCE and ended with Athens' surrender in 404 BCE.",
    "deeper": "After early fighting, plague and a failed expedition weakened Athens until Sparta forced surrender in 404 BCE.",
}


def test_gdp_whats_next_asks_a_gdp_calculation() -> None:
    reply = stuck_nudge_reply(
        {
            "id": "g2",
            "label": GDP_G2["text"],
            "child_text": GDP_G2["child_text"],
            "shown": 0,
            "goal": GDP_G2,
        }
    )
    folded = reply.casefold()
    assert "calculate gdp" in folded
    assert "120 to 126" not in folded
    assert "inflation rate" not in folded
    assert "missing piece" not in folded
    assert reply.count("?") == 1
    assert stuck_question_ready(reply) is True


def test_gdp_calculate_is_not_scored_as_inflation() -> None:
    five = "Inflation is (126 − 120) ÷ 120 × 100 = 5%."
    gdp = (
        "GDP is 80 + 20 + 15 + (10 − 20) = 105 because consumption, investment, "
        "government spending, and net exports add up, and imports are subtracted."
    )
    assert answer_layer(five, GDP_G2, "How do you calculate GDP?") != "deeper"
    assert answer_layer(five, INFLATION_G1, "How do you find the inflation rate?") == "deeper"
    assert answer_layer(gdp, GDP_G2, "How do you calculate GDP from those spending parts?") in {"basic", "deeper"}
    spec = {"finish_depth": "deeper", "outcomes": [GDP_G2], "items": [GDP_G2]}
    state = new_item_state(spec)
    apply_claims(
        state,
        spec,
        {
            "scored": [{
                "seq": 2,
                "goals": [{
                    "item_id": "g2",
                    "checks_met": [True, True],
                    "own_words_met": True,
                    "quote": "5%",
                    "level": 2,
                    "depth": "deeper",
                }],
                "help_requested": False,
                "question_asked": False,
            }],
            "revealed": [],
        },
        messages=[
            {"seq": 1, "role": "assistant", "content": "How do you calculate GDP?"},
            {"seq": 2, "role": "user", "content": five},
        ],
        expression_style="conversational",
        source="tutor",
    )
    recompute(state)
    assert int(state["goals"]["g2"]["depth_shown"] or 0) < 2
    assert state["ready_to_close"] is False


def test_wrong_map_sentence_does_not_raise_deeper_or_ready_to_close() -> None:
    spec = {"finish_depth": "deeper", "outcomes": [WW1_G3], "items": [WW1_G3]}
    asked = "What do the labels on this pre-1914 map show about South Slavs?"
    wrongs = [
        "Maybe it means the South Slavs were already a separate country inside Austria-Hungary, so there wasn't much tension.",
        "The map shows South Slavs were all part of Serbia, so Austria-Hungary didn't rule them.",
    ]
    for wrong in wrongs:
        assert answer_layer(wrong, WW1_G3, asked) != "deeper"
        state = new_item_state(spec)
        apply_claims(
            state,
            spec,
            {
                "scored": [{
                    "seq": 2,
                    "goals": [{
                        "item_id": "g3",
                        "checks_met": [True, True],
                        "own_words_met": True,
                        "quote": "South Slavs",
                        "level": 2,
                        "depth": "deeper",
                    }],
                    "help_requested": False,
                    "question_asked": False,
                }],
                "revealed": [],
            },
            messages=[
                {"seq": 1, "role": "assistant", "content": asked},
                {"seq": 2, "role": "user", "content": wrong},
            ],
            expression_style="conversational",
            source="tutor",
        )
        recompute(state)
        assert int(state["goals"]["g3"]["depth_shown"] or 0) < 2
        assert state["ready_to_close"] is False
        assert verdict(state) is None


def test_drawing_or_astronomy_line_does_not_credit_the_lesson_goal() -> None:
    drawing = "I'm curious about drawing—how do you make hands look less weird? I keep messing them up."
    astronomy = "Could we talk about how astronomers figure out what distant planets are made of?"
    gdp_open = "How can GDP show what a country produces? Curious what you already think."
    war_open = "How did the war change from 431 BCE to 404 BCE?"
    assert answer_layer(drawing, GDP_G1, gdp_open) == ""
    assert answer_layer(astronomy, GREECE_WAR, war_open) == ""
    spec = {"finish_depth": "deeper", "outcomes": [GDP_G1], "items": [GDP_G1]}
    state = new_item_state(spec)
    apply_claims(
        state,
        spec,
        {
            "scored": [{
                "seq": 2,
                "goals": [{
                    "item_id": "g1",
                    "checks_met": [True, True],
                    "own_words_met": True,
                    "quote": "drawing",
                    "level": 2,
                    "depth": "deeper",
                }],
                "help_requested": False,
                "question_asked": True,
            }],
            "revealed": [],
        },
        messages=[
            {"seq": 1, "role": "assistant", "content": gdp_open},
            {"seq": 2, "role": "user", "content": drawing},
        ],
        expression_style="conversational",
        source="tutor",
    )
    recompute(state)
    assert int(state["goals"]["g1"]["depth_shown"] or 0) == 0
    assert state["ready_to_close"] is False


def test_idk_and_a_one_word_reply_get_the_same_shorter_question() -> None:
    assert is_bare_yes("idk")
    assert is_bare_yes("cake")
    prior = "If the scoreboard reads 108 and last season it read 100, what does the 108 tell you that the 8% doesn't?"
    for child in ("idk", "cake"):
        rewritten = rewrite_child_cue_reply(
            "Great — let's begin. Today we learn the topic.",
            child,
            [{"role": "assistant", "content": prior}],
            {"goals": {}, "last_recorded": []},
            {"outcomes": [INFLATION_G2], "finish_depth": "deeper"},
            [],
        )
        folded = rewritten.casefold()
        assert "today we learn" not in folded
        assert "?" in rewritten
        assert "108" in rewritten or "scoreboard" in folded


def test_a_correct_basic_pick_leaves_one_follow_up_question() -> None:
    asked = "That pick is right. If the bell keeps ringing and no food comes, what happens to the watering?"
    reply = rewrite_child_cue_reply(
        asked,
        "The conditioned stimulus",
        [{"role": "assistant", "content": "After training, what is the bell?"}],
        {
            "goals": {"g1": {"depth_shown": 1, "level_shown": 1, "priority": "core"}},
            "finish_depth": "deeper",
            "last_recorded": [{"what": "check", "result": "counted", "item_id": "g1"}],
        },
        {
            "finish_depth": "deeper",
            "outcomes": [{
                "id": "g1",
                "text": "Name the conditioned stimulus.",
                "child_text": "Name the conditioned stimulus.",
                "priority": "core",
            }],
        },
        [],
    )
    assert reply == asked
    assert reply.count("?") == 1
    assert "say that idea in one sentence" not in reply.casefold()


def test_resume_requeues_a_route_error_chat_with_no_student_turn() -> None:
    with SessionLocal() as db:
        run = HarnessRun(status="completed")
        db.add(run)
        db.flush()
        failed = HarnessChat(run_id=run.id, status="failed", ended_how="route_error", turn_count=0)
        finished = HarnessChat(run_id=run.id, status="completed", ended_how="completed", turn_count=4)
        later_fail = HarnessChat(run_id=run.id, status="failed", ended_how="route_error", turn_count=3)
        db.add_all([failed, finished, later_fail])
        db.flush()
        resumed = resume_run(db, run.id)
        assert resumed["status"] == "running"
        db.refresh(failed)
        db.refresh(finished)
        db.refresh(later_fail)
        assert failed.status == "queued"
        assert failed.ended_how == ""
        assert finished.status == "completed"
        assert later_fail.status == "failed"
