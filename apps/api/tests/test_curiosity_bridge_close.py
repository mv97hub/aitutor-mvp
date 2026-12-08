"""A clean curiosity pass teaches the bridge, then the walk advances.

No model call. The next activity stays in a later message. Scoring, the wonder
cap, a revealed summary, and a last-block summary check stay as they are.
"""

from app.block_score import score_supported_turn
from app.kc_loop import forecast_this_turn, reply_without_new_question, resolve_block_turn
from app.kc_prompt import _side_question_reply, block_uses_choice_widget, on_screen_choice
from app.models import default_kc_tutor_config
from tests.test_kc_prompt import _goal, _node, _section, _student, _text

BRIDGE = "The room warms the ice, so the ice melts."
CFG = default_kc_tutor_config()
WONDER = {
    "id": "wonder",
    "type": "curiosity",
    "data": {
        "phenomenon_hook": "A cup of ice disappears on the counter.",
        "prediction_question": "Where does the ice go?",
        "bridge_to_unit": BRIDGE,
    },
}
NEXT = {"id": "next", "type": "topic_goal", "data": {"topic": "Next", "goal": "Explain melting."}}
GUESS = "I think the ice turns into water."


def _blocks(*, later: bool = True) -> list[dict]:
    rows = [dict(WONDER)]
    if later:
        rows.append(dict(NEXT))
    return rows


def _prompt(
    answer: str,
    *,
    later: bool = True,
    state: dict | None = None,
    goal_kind: str = "mastery",
    response_length: str = "balanced",
):
    active = {"substep": "hook_and_predict"}
    if state:
        active.update(state)
    return _text(
        node=_node(blocks=_blocks(later=later), misconceptions=[]),
        goal=_goal(kind=goal_kind, minutes=8 if goal_kind == "time_boxed" else None),
        student=_student(child_profile={"response_length": response_length}),
        opening=False,
        attempts=int(active.get("block_attempts") or 0),
        last_answer=answer,
        last_messages=f"user: {answer}",
        active_block_state=active,
        fragment=False,
    )


def _correct_branch(text: str) -> str:
    turn = _section(text, "This turn")
    assert "If correct:" in turn
    return turn.split("If not:", 1)[0]


def _resolve(answer: str, *, passed: bool, later: bool = True, **state):
    active = {"substep": "hook_and_predict"}
    active.update(state)
    return resolve_block_turn(
        decision="advance" if passed else "stay",
        substep_passed=passed,
        block_complete=False,
        rubric_met=[],
        stored_rubric=[],
        matched_wrong="",
        blocks=_blocks(later=later),
        step=0,
        active_block_state=active,
        block_results=[],
        move_attempts=int(active.get("move_attempts") or 0),
        hint_tier="nudge",
        reveals=0,
        enrichment_turns=0,
        cfg=CFG,
        goal=None,
        last_misconception="",
        answer=answer,
    )


def test_a_clean_mid_pass_teaches_the_bridge_and_still_advances() -> None:
    closed = _resolve(GUESS, passed=True)
    assert closed.advance_block is True
    assert closed.unit_complete is False
    assert closed.next_step == 1
    assert closed.next_block_state.get("substep") != "summary_check"
    assert closed.block_results[-1]["outcome"] == "engaged"

    forecast = forecast_this_turn(
        blocks=_blocks(),
        step=0,
        active_block_state={"substep": "hook_and_predict"},
        block_results=[],
        answer=GUESS,
        cfg=CFG,
        goal=None,
        stored_rubric=[],
        move_attempts=0,
        hint_tier="nudge",
        reveals=0,
        enrichment_turns=0,
    )
    assert forecast.depends_on_model is True
    assert forecast.if_correct is not None
    assert forecast.if_correct.speech == "close"
    assert forecast.if_correct.advance_block is True
    assert forecast.if_correct.unit_complete is False
    assert forecast.if_not is not None
    assert forecast.if_not.speech == "stay"

    text = _prompt(GUESS)
    correct = _correct_branch(text)
    assert "Teach this bridge in two to four sentences:" in correct
    assert BRIDGE in correct
    assert "Ask no question." in correct
    assert "Do not praise." in correct
    assert "Set decision to advance." in correct
    assert "The next part arrives in its own message." in correct
    assert "Do not open the next part" in correct
    assert "Close in one sentence." not in correct
    assert "Begin the next block in this same reply." not in text
    stayed = text.split("If not:", 1)[1]
    assert "Set decision to stay." in stayed
    assert "two to four sentences" not in stayed
    assert "On a passed curiosity hook, the stance does not ask." in text
    assert "A reply that teaches the bridge asks no question." in text

    scored = score_supported_turn(
        decision="advance",
        substep_passed=True,
        block_complete=False,
        rubric_met=[],
        stored_rubric=[],
        matched_wrong="",
        blocks=_blocks(),
        step=0,
        active_block_state={"substep": "hook_and_predict"},
        block_results=[],
        move_attempts=0,
        hint_tier="nudge",
        reveals=0,
        enrichment_turns=0,
        cfg=CFG,
        goal=None,
        last_misconception="",
        answer=GUESS,
    )
    row = scored.block_results[-1]
    assert scored.advance_block is True
    assert scored.unit_complete is False
    assert row["outcome"] == "unassessed"
    assert row["verdict"] == "unassessed"


def test_a_time_boxed_clean_pass_states_the_bridge_in_a_shorter_reply() -> None:
    text = _prompt(GUESS, goal_kind="time_boxed")
    correct = _correct_branch(text)
    assert f"State this bridge: {BRIDGE}" in correct
    assert "A shorter reply is enough." in correct
    assert "Do not reduce it to one word." in correct
    assert "Ask no question." in correct
    assert "Set decision to advance." in correct
    assert "The next part arrives in its own message." in correct
    assert "two to four sentences" not in correct
    assert "Close in one sentence." not in correct


def test_bite_sized_still_teaches_the_bridge_in_two_short_sentences() -> None:
    text = _prompt(GUESS, response_length="bite_sized")
    correct = _correct_branch(text)
    turn = _section(text, "This turn")
    assert f"Teach this bridge in two short sentences: {BRIDGE}" in correct
    assert "two to four sentences" not in correct
    assert "Ask no question." in correct
    assert "at most 2 short sentences" in turn


def test_the_last_curiosity_block_still_opens_summary_check() -> None:
    closed = _resolve(GUESS, passed=True, later=False)
    assert closed.advance_block is False
    assert closed.unit_complete is False
    assert closed.next_block_state["substep"] == "summary_check"

    text = _prompt(GUESS, later=False)
    assert "Teach this bridge" not in text
    assert "Do you have a question for me before we finish?" in text
    assert "Close in one sentence." not in _section(text, "This turn")


def test_a_revealed_summary_and_a_yes_close_stay_one_sentence() -> None:
    revealed = _text(
        node=_node(blocks=_blocks(), misconceptions=[]),
        opening=False,
        last_answer="move on",
        active_block_state={
            "substep": "summary_check",
            "last_task_substep": "hook_and_predict",
            "revealed_substep": True,
        },
        fragment=False,
    )
    revealed_turn = _section(revealed, "This turn")
    assert "Close in one sentence." in revealed_turn
    assert "This reply closes in one sentence and asks no question." in revealed_turn
    assert "Teach this bridge" not in revealed
    assert "two to four sentences" not in revealed_turn

    agreed = _text(
        node=_node(blocks=_blocks(), misconceptions=[]),
        opening=False,
        last_answer="yes",
        active_block_state={
            "substep": "summary_check",
            "last_task_substep": "hook_and_predict",
            "revealed_substep": False,
        },
        fragment=False,
    )
    assert "Close in one sentence." in agreed
    assert "Teach this bridge" not in agreed
    assert "Do not praise." in agreed


def test_a_side_question_does_not_teach_the_bridge_yet() -> None:
    text = _prompt("what does melt mean?")
    assert "Teach this bridge" not in text
    assert "Answer the learner's side question" in text or "Answer that question" in text


def test_the_wonder_cap_still_reveals_the_summary() -> None:
    missed = _resolve("idk", passed=False, move_attempts=1)
    assert missed.advance_block is False
    assert missed.unit_complete is False
    assert missed.next_block_state["substep"] == "summary_check"
    assert missed.next_block_state["revealed_substep"] is True
    assert missed.block_results == []


FREE_TIME = "How did people spend their free time in Elizabethan England?"
WONDER_PAYLOAD = "\n".join(
    [
        FREE_TIME,
        f"wb_1. {FREE_TIME}",
        "wb_2. What determined a person's social status?",
        "wb_3. How did religion influence daily life?",
    ]
)
FAST = {**CFG, "opt_in_summary_check": True, "interactive_stage_choices": True}


def _fast_wonder() -> dict:
    data = dict(WONDER["data"])
    data["wonder_branches"] = [
        FREE_TIME,
        "What determined a person's social status?",
        "How did religion influence daily life?",
    ]
    return {"id": "wonder", "type": "curiosity", "data": data}


def test_a_question_shaped_wonder_branch_on_a_fast_open_hook_advances() -> None:
    block = _fast_wonder()
    blocks = [block, dict(NEXT)]
    state = {"substep": "hook_and_predict", "fast_open": True}
    assert block_uses_choice_widget(block, "hook_and_predict", state, FAST) is False
    assert on_screen_choice(block, "hook_and_predict", state, FAST) is None

    closed = resolve_block_turn(
        decision="advance",
        substep_passed=True,
        block_complete=False,
        rubric_met=[],
        stored_rubric=[],
        matched_wrong="",
        blocks=blocks,
        step=0,
        active_block_state=dict(state),
        block_results=[],
        move_attempts=0,
        hint_tier="nudge",
        reveals=0,
        enrichment_turns=0,
        cfg=FAST,
        goal=None,
        last_misconception="",
        answer=WONDER_PAYLOAD,
    )
    assert closed.advance_block is True
    assert closed.next_step == 1
    assert closed.next_block_state.get("substep") != "hook_and_predict"

    forecast = forecast_this_turn(
        blocks=blocks,
        step=0,
        active_block_state=dict(state),
        block_results=[],
        answer=WONDER_PAYLOAD,
        cfg=FAST,
        goal=None,
        stored_rubric=[],
        move_attempts=0,
        hint_tier="nudge",
        reveals=0,
        enrichment_turns=0,
    )
    assert forecast.depends_on_model is True
    assert forecast.if_correct is not None
    assert forecast.if_correct.speech == "close"
    assert forecast.if_correct.advance_block is True
    assert forecast.if_not is not None
    assert forecast.if_not.speech == "stay"

    text = _text(
        node=_node(blocks=blocks, misconceptions=[]),
        opening=False,
        last_answer=WONDER_PAYLOAD,
        last_messages=f"user: {FREE_TIME}",
        active_block_state=dict(state),
        fragment=False,
    )
    assert "The child will pick on screen" not in text
    assert "The child will type" in text
    assert "Optional wonder branches:" in text
    assert f"The last answer was: {FREE_TIME}" in text
    correct = _correct_branch(text)
    assert "Teach this bridge" in correct
    assert "Ask no question." in correct
    assert "Side question:" not in text
    assert "wb_1" not in text

    asked = _side_question_reply(WONDER_PAYLOAD)
    assert FREE_TIME in asked
    assert "wb_1" not in asked
    assert "wb_2" not in asked
    assert "wb_3" not in asked


def test_a_hook_aside_stays_and_a_string_of_them_closes_the_hook() -> None:
    block = _fast_wonder()
    blocks = [block, dict(NEXT)]
    aside = _text(
        node=_node(blocks=blocks, misconceptions=[]),
        opening=False,
        last_answer="what does leisure mean?",
        active_block_state={"substep": "hook_and_predict", "fast_open": True},
        fragment=False,
    )
    assert "Teach this bridge" not in aside
    assert "Answer that question" in aside or "Answer the learner's side question" in aside

    state = {"substep": "hook_and_predict", "fast_open": True}
    move_attempts = 0
    reveals = 0
    for _ in range(6):
        held = resolve_block_turn(
            decision="stay",
            substep_passed=False,
            block_complete=False,
            rubric_met=[],
            stored_rubric=[],
            matched_wrong="",
            blocks=blocks,
            step=0,
            active_block_state=state,
            block_results=[],
            move_attempts=move_attempts,
            hint_tier="nudge",
            reveals=reveals,
            enrichment_turns=0,
            cfg=FAST,
            goal=None,
            last_misconception="",
            answer="what?",
        )
        if held.advance_block or held.unit_complete or held.next_block_state.get("substep") != "hook_and_predict":
            break
        state = held.next_block_state
        move_attempts = held.move_attempts
        reveals = held.reveals
    else:
        raise AssertionError("the stall cap left the hook open")
    assert held.advance_block or held.unit_complete or held.next_block_state.get("substep") != "hook_and_predict"


def test_a_case_predict_pick_leaves_predict_when_the_case_text_asks() -> None:
    case = {
        "id": "cases",
        "type": "case_study",
        "data": {
            "case_a": "How did a farm day start?",
            "case_b": "How does a school day start?",
            "prediction_prompt": "Which day changed more?",
            "invariant_principle": "The day still starts with work.",
        },
    }
    state = {"substep": "predict", "fast_open": True}
    choice = on_screen_choice(case, "predict", state, FAST)
    assert choice is not None
    assert [item["id"] for item in choice["choices"]] == ["case-a", "case-b"]
    assert on_screen_choice(case, "contrast_and_rule", state, FAST) is None
    assert on_screen_choice(case, "transfer", state, FAST) is None
    payload = "\n".join(
        [
            "How did a farm day start?",
            "case-a. How did a farm day start?",
            "case-b. How does a school day start?",
        ]
    )
    moved = resolve_block_turn(
        decision="stay",
        substep_passed=False,
        block_complete=False,
        rubric_met=[],
        stored_rubric=[],
        matched_wrong="",
        blocks=[case, dict(NEXT)],
        step=0,
        active_block_state=dict(state),
        block_results=[],
        move_attempts=0,
        hint_tier="nudge",
        reveals=0,
        enrichment_turns=0,
        cfg=FAST,
        goal=None,
        last_misconception="",
        answer=payload,
    )
    assert moved.next_block_state["substep"] == "contrast_and_rule"
    assert moved.next_step == 0


def test_a_unit_ending_reply_drops_the_question() -> None:
    spoken = (
        "Right — rank was inherited, not earned. "
        "Faith was a public duty. "
        "So give me the whole picture in your own words — one sentence on rank, one on faith, one on learning and leisure. "
        "Say it the way you'd say it to your friend."
    )
    closed = reply_without_new_question(spoken)
    assert "rank was inherited" in closed
    assert "Faith was a public duty." in closed
    assert "give me" not in closed.lower()
    assert "Say it" not in closed
    assert "?" not in closed
    assert reply_without_new_question("You've finished.") == "You've finished."


def test_fast_open_curiosity_header_is_not_a_second_substep() -> None:
    from types import SimpleNamespace

    from app.kc import _session_block_progress
    from app.kc_prompt import format_active_substep_label

    block = _fast_wonder()
    assert format_active_substep_label(block, "hook_and_predict", FAST, {"fast_open": True}) == ""
    plain = format_active_substep_label(block, "hook_and_predict", None, {"substep": "hook_and_predict"})
    assert "1 of 2" in plain
    node = SimpleNamespace(title="Elizabethan England", blocks=[block])
    session = SimpleNamespace(
        step=0,
        status="in_progress",
        active_block_state={"substep": "hook_and_predict", "fast_open": True},
        block_results=[],
    )
    label = _session_block_progress(node, session, FAST)["active_substep_label"]
    assert label == ""
    assert "1 of 2" not in label


def test_other_blocks_still_close_in_one_sentence() -> None:
    topic = {
        "id": "topic",
        "type": "topic_goal",
        "data": {
            "topic": "Ice",
            "goal": "Say the room warms the ice.",
            "acceptance_criteria": "The room warms the ice.",
        },
    }
    text = _text(
        node=_node(blocks=[topic, dict(NEXT)], misconceptions=[]),
        opening=False,
        last_answer="The room warms the ice.",
        active_block_state={"substep": "main"},
        fragment=False,
    )
    assert "Close in one sentence." in _section(text, "This turn")
    assert "Teach this bridge" not in text
