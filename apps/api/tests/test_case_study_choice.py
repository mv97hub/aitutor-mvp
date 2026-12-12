"""The predict card is a one-case question. A prompt that needs both cases is typed.

No model call. Contrast and transfer stay typed. A question-shaped case is still
a pick when the one-case card is up.
"""

from app.kc_loop import resolve_block_turn
from app.kc_prompt import (
    case_predict_is_single_pick,
    format_active_substep_label,
    on_screen_choice,
)
from app.models import default_kc_tutor_config
from app.stage_cards import deterministic_block_opening_speech
from tests.test_kc_prompt import _node, _section, _text

CFG = default_kc_tutor_config()
GUIDE = "Which description is the guide?"
MELINA = "Which description matches Melina, and which matches Margit?"
HARNESS = "Which town can feed more residents at lower cost, and what shared factor explains both cases?"
CASE_A = "She leads travelers through the woods with a lantern."
CASE_B = "She holds the castle in armor."
NEXT = {"id": "next", "type": "topic_goal", "data": {"topic": "Next", "goal": "Explain the contrast."}}


def _case(prompt: str, *, case_a: str = CASE_A, case_b: str = CASE_B) -> dict:
    return {
        "id": "cases",
        "type": "case_study",
        "data": {
            "case_a": case_a,
            "case_b": case_b,
            "prediction_prompt": prompt,
            "invariant_principle": "A role is what the person does, not the name.",
            "transfer_prompt": "Who is the guide in a new town?",
            "transfer_expected": "The person who leads travelers.",
        },
    }


def _turn(block: dict, answer: str, *, passed: bool, state: dict | None = None, move_attempts: int = 0):
    active = {"substep": "predict"}
    if state:
        active.update(state)
    return resolve_block_turn(
        decision="stay",
        substep_passed=passed,
        block_complete=False,
        rubric_met=[],
        stored_rubric=[],
        matched_wrong="",
        blocks=[block, dict(NEXT)],
        step=0,
        active_block_state=active,
        block_results=[],
        move_attempts=move_attempts,
        hint_tier="nudge",
        reveals=0,
        enrichment_turns=0,
        cfg=CFG,
        goal=None,
        last_misconception="",
        answer=answer,
    )


def _prompt(block: dict) -> str:
    return _text(
        node=_node(blocks=[block], misconceptions=[]),
        opening=False,
        last_answer="",
        active_block_state={"substep": "predict"},
        fragment=False,
    )


def test_a_one_case_question_is_the_predict_card() -> None:
    assert case_predict_is_single_pick(GUIDE)
    assert case_predict_is_single_pick("Which fits?")
    assert case_predict_is_single_pick("Which day changed more?")
    assert case_predict_is_single_pick("Which has healthier willow trees?")
    assert case_predict_is_single_pick("Which of the two cases is the guide?")
    assert case_predict_is_single_pick("Which town is safer and richer?")
    assert case_predict_is_single_pick("")

    block = _case(GUIDE, case_a="How did a farm day start?", case_b="How does a school day start?")
    choice = on_screen_choice(block, "predict", {"substep": "predict"}, CFG)
    assert choice is not None
    assert choice["type"] == "single"
    assert choice["prompt"] == GUIDE
    assert choice["explain"] is False
    assert [item["id"] for item in choice["choices"]] == ["case-a", "case-b"]
    assert "is_correct" not in choice
    assert all("is_correct" not in item for item in choice["choices"])
    assert on_screen_choice(block, "contrast_and_rule", {"substep": "contrast_and_rule"}, CFG) is None
    assert on_screen_choice(block, "transfer", {"substep": "transfer"}, CFG) is None
    assert format_active_substep_label(block, "predict", CFG).startswith("Predict")

    opener = deterministic_block_opening_speech(block, "predict", CFG)
    assert "Case A:" in opener
    assert "Case B:" in opener
    assert "How did a farm day start?" in opener
    assert "How does a school day start?" in opener
    assert GUIDE not in opener
    assert deterministic_block_opening_speech(block, "transfer", CFG).count(GUIDE) == 1

    taught = _prompt(block)
    assert "The child will pick on screen." in taught
    assert "The choice card asks: Which description is the guide?" in _section(taught, "What to teach")
    assert "Do not say that pick is right, and do not fill in the other case" in taught
    assert "Show both cases together." in _section(taught, "How to teach")
    assert "Show one case at a time." not in taught

    tapped = "\n".join(
        [
            "How did a farm day start?",
            "case-a. How did a farm day start?",
            "case-b. How does a school day start?",
        ]
    )
    moved = _turn(block, tapped, passed=False)
    assert moved.next_block_state["substep"] == "contrast_and_rule"
    assert moved.next_step == 0


def test_a_prompt_that_needs_both_cases_is_typed() -> None:
    for prompt in (
        MELINA,
        HARNESS,
        "What stays the same?",
        "How do Case A and Case B compare on Rome?",
        "If the US withdrew its loans in 1928, which group would be more vulnerable and why?",
        "Match each case to a name.",
    ):
        assert case_predict_is_single_pick(prompt) is False, prompt

    block = _case(MELINA)
    assert on_screen_choice(block, "predict", {"substep": "predict"}, CFG) is None
    assert on_screen_choice(block, "contrast_and_rule", {"substep": "contrast_and_rule"}, CFG) is None
    assert on_screen_choice(block, "transfer", {"substep": "transfer"}, CFG) is None
    assert format_active_substep_label(block, "predict", CFG).startswith("Predict")

    opener = deterministic_block_opening_speech(block, "predict", CFG)
    assert opener.count(MELINA) == 1
    assert "Case A:" in opener and CASE_A in opener
    assert "Case B:" in opener and CASE_B in opener
    assert deterministic_block_opening_speech(block, "", CFG) == opener
    contrast = deterministic_block_opening_speech(block, "contrast_and_rule", CFG)
    assert contrast == (
        f"Case A: {CASE_A}\nCase B: {CASE_B}\n\nWhat general rule explains the difference?"
    )
    assert MELINA not in contrast

    taught = _prompt(block)
    assert "The child will type." in taught
    assert "The choice card asks" not in taught
    assert "covers both halves" in _section(taught, "What to teach")
    assert "Do not announce the mapping for both cases" in taught
    assert "Show both cases together." in _section(taught, "How to teach")
    assert "Show one case at a time." not in taught

    harness = _case(HARNESS)
    assert on_screen_choice(harness, "predict", {"substep": "predict"}, CFG) is None
    assert HARNESS in deterministic_block_opening_speech(harness, "predict", CFG)


def test_one_case_does_not_pass_a_both_cases_prediction() -> None:
    block = _case(MELINA)
    tapped = "\n".join(
        [
            CASE_A,
            f"case-a. {CASE_A}",
            f"case-b. {CASE_B}",
        ]
    )
    held = _turn(block, tapped, passed=True)
    assert held.next_block_state["substep"] == "predict"
    assert held.move_attempts == 1
    assert held.next_block_state.get("prediction_supplied") is not True

    named = _turn(block, "case-a", passed=True)
    assert named.next_block_state["substep"] == "predict"

    state = {"substep": "predict"}
    attempts = 0
    result = held
    for _ in range(3):
        result = _turn(block, CASE_A, passed=True, state=state, move_attempts=attempts)
        state = result.next_block_state
        attempts = result.move_attempts
    assert result.next_block_state["substep"] == "contrast_and_rule"
    assert result.next_block_state["prediction_supplied"] is True


def test_a_reply_that_covers_both_cases_passes_predict() -> None:
    block = _case(MELINA)
    both = _turn(block, f"{CASE_A} {CASE_B}", passed=False)
    assert both.next_block_state["substep"] == "contrast_and_rule"
    assert both.next_block_state.get("prediction_supplied") is not True

    roles = _turn(block, "Melina is the guide, and Margit is the warrior.", passed=True)
    assert roles.next_block_state["substep"] == "contrast_and_rule"


def test_the_line_picker_stays_a_different_card() -> None:
    flaw = {
        "id": "flaw",
        "type": "spot_the_flaw",
        "data": {"rookie_work": "Line one is wrong.\nLine two is also wrong."},
    }
    choice = on_screen_choice(flaw, "critique", {}, {"interactive_stage_choices": True})
    assert choice is not None
    assert choice["type"] == "flaw"
