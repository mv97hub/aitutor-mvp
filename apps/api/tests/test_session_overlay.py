"""A chat's levers change the next prompt and leave the other child alone."""

import uuid

from app.kc_loop import resolve_block_turn
from app.kc_prompt import max_retries_for_block
from app.models import KcSession, default_kc_tutor_config
from app.session_overlay import normalize_session_overlay, overlay_tutor_config, save_session_overlay
from tests.test_kc_prompt import _bundle, _profile, _student
from tests.test_worked_example_reveal import WORKED

CHILD = {
    "response_length": "balanced",
    "challenge_appetite": "steady",
    "explanation_style": "concrete_examples",
    "communication_tone": "warm_and_encouraging",
    "reading_level": "on_grade",
    "expression_style": "short_phrases",
    "learning_support": "none",
    "interest_tags": [],
    "interests": "",
}

OVERLAY = {
    "child": {"response_length": "detailed"},
    "blocks": {"topic_goal": {"explanation_depth": 5}},
}


def test_length_and_depth_change_the_next_prompt_for_this_child_only() -> None:
    profile = _profile(kc_tutor_config=default_kc_tutor_config())
    ada = _student(child_profile=dict(CHILD), modality="concrete_examples")
    bea = _student(
        slug="bea",
        display_name="Bea",
        child_profile=dict(CHILD),
        modality="concrete_examples",
    )
    first = _bundle(student=ada, profile=profile, session_overlay=OVERLAY, fragment=False)
    second = _bundle(student=bea, profile=profile, fragment=False)

    assert "Keep response length detailed" in first["system_prompt"]
    assert "Teach thoroughly with step-by-step scaffolding" in first["system_prompt"]
    assert "Keep response length balanced" in second["system_prompt"]
    assert "balanced 2-3 sentence explanation" in second["system_prompt"]
    assert "Teach thoroughly with step-by-step scaffolding" not in second["system_prompt"]
    assert profile.kc_tutor_config["blocks"]["topic_goal"]["explanation_depth"] == 3
    assert ada.child_profile["response_length"] == "balanced"
    assert bea.child_profile["response_length"] == "balanced"


def test_saving_levers_does_not_reset_the_step_tries_or_reveals() -> None:
    session = KcSession(
        student_id=uuid.uuid4(),
        goal_id=uuid.uuid4(),
        kc_id=uuid.uuid4(),
        step=4,
        move_attempts=2,
        reveals=1,
    )
    session.active_block_state = {"substep": "faded_step", "dialogue_turns": 3}
    session.session_overlay = {}
    save_session_overlay(
        session,
        {"blocks": {"worked_example": {"max_retries_before_reveal": 1}}},
    )
    assert session.step == 4
    assert session.move_attempts == 2
    assert session.reveals == 1
    assert session.active_block_state == {"substep": "faded_step", "dialogue_turns": 3}
    assert session.session_overlay == {"blocks": {"worked_example": {"max_retries_before_reveal": 1}}}


def test_the_next_miss_uses_the_new_cap_and_the_cap_change_does_not_reveal() -> None:
    base = default_kc_tutor_config()
    overlaid = overlay_tutor_config(
        base,
        {"blocks": {"worked_example": {"max_retries_before_reveal": 1}}},
    )
    assert base["blocks"]["worked_example"]["max_retries_before_reveal"] == 2
    assert max_retries_for_block(WORKED, base, None) == 2
    assert max_retries_for_block(WORKED, overlaid, None) == 1
    spent = 0
    reveals = 0
    step = 0
    held = _worked("no idea", cfg=base, move_attempts=spent, reveals=reveals, step=step)
    assert held.reveals == 0
    assert held.hint_tier != "reveal"
    assert spent == 0 and reveals == 0 and step == 0
    revealed = _worked("no idea", cfg=overlaid, move_attempts=spent, reveals=reveals, step=step)
    assert revealed.reveals == 1
    assert revealed.next_step == 0
    assert revealed.next_block_state["substep"] == "faded_step"
    assert revealed.next_block_state["revealed_substep"] is True
    assert revealed.advance_block is False


def test_the_overlay_refuses_shared_profile_fields() -> None:
    try:
        normalize_session_overlay({"overarching": {"close_summary_depth": "concise"}})
    except ValueError as exc:
        assert "close_summary_depth" in str(exc)
    else:
        raise AssertionError("close summary depth was stored")
    try:
        normalize_session_overlay({"blocks": {"explanation": {"allow_depth_override_student_length": False}}})
    except ValueError as exc:
        assert "allow_depth_override_student_length" in str(exc)
    else:
        raise AssertionError("the length switch was stored")


def _worked(answer: str, *, cfg: dict, move_attempts: int, reveals: int, step: int):
    return resolve_block_turn(
        decision="stay",
        substep_passed=False,
        block_complete=False,
        rubric_met=[],
        stored_rubric=[],
        matched_wrong="",
        blocks=[dict(WORKED), {"id": "next", "type": "topic_goal", "data": {"topic": "Next", "goal": "Next."}}],
        step=step,
        active_block_state={"substep": "faded_step", "dialogue_turns": 1},
        block_results=[],
        move_attempts=move_attempts,
        hint_tier="nudge",
        reveals=reveals,
        enrichment_turns=0,
        cfg=cfg,
        goal=None,
        last_misconception="",
        answer=answer,
    )
