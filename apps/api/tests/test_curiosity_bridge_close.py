"""A clean curiosity pass teaches the bridge, then the walk advances.

No model call. The next activity stays in a later message. Scoring, the wonder
cap, a revealed summary, and a last-block summary check stay as they are.
"""

from app.block_score import score_supported_turn
from app.kc_loop import forecast_this_turn, resolve_block_turn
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
    text = _prompt("Why does the ice disappear?")
    assert "Teach this bridge" not in text
    assert "Answer the learner's side question" in text or "Answer that question" in text


def test_the_wonder_cap_still_reveals_the_summary() -> None:
    missed = _resolve("idk", passed=False, move_attempts=1)
    assert missed.advance_block is False
    assert missed.unit_complete is False
    assert missed.next_block_state["substep"] == "summary_check"
    assert missed.next_block_state["revealed_substep"] is True
    assert missed.block_results == []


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
