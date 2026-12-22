"""Tier 3: State-machine invariant and property tests across all 11 block types.

Verifies universal guarantees that should NEVER regress:
1. Valid-action monotonicity: clicking any offered action chip never rewinds
   substep backward or penalizes move_attempts (directly guards the mcq +
   fast_open Continue-button trap).
2. Substep legality: active_block_state["substep"] is always legal for the
   active block and effective config.
3. Bounded termination: every block closes within a bounded turn budget.
4. Participation non-pollution: curiosity and explanation never produce a
   known/fragile verdict or overwrite an existing known component.
"""

from __future__ import annotations

import pytest

from app.kc import _block_context, apply_decision, record_speech, session_out
from app.kc_prompt import substeps_for_block
from app.models import ALL_BLOCK_TYPES, KcState
from tests._closure_fixtures import (
    cleanup_closure_rows,
    drive_turn,
    make_authored_block,
    open_test_session,
    passing_answer_for,
    wrong_answer_for,
)


@pytest.fixture(scope="module", autouse=True)
def _cleanup_closure_test_rows():
    yield
    cleanup_closure_rows()


def _assert_substep_legal(db, session, node) -> None:
    if session.status == "completed":
        return
    _profile, _goal, _messages, _fragment, cfg, blocks, index, block, state = _block_context(db, session, node)
    assert block is not None
    legal = set(substeps_for_block(block, cfg))
    if block.get("type") == "mcq":
        legal.add("awaiting_why")
    actual = str(state.get("substep") or "")
    assert actual in legal, (
        f"Illegal substep {actual!r} for block={block.get('type')} (step={index}, fast_open={state.get('fast_open')}); "
        f"legal={sorted(legal)}"
    )


@pytest.mark.parametrize("btype", ALL_BLOCK_TYPES)
@pytest.mark.parametrize("fast_open", [False, True], ids=["standard", "fast_open"])
def test_substep_legality_and_valid_action_monotonicity(btype: str, fast_open: bool) -> None:
    """Every turn stays in a legal substep, and clicking any Continue chip strictly advances without penalty."""
    db, _student, _goal, node, session = open_test_session(
        [make_authored_block(btype, block_id=f"blk_{btype}_inv")],
        fast_open=fast_open,
    )
    try:
        _assert_substep_legal(db, session, node)
        for _ in range(12):
            cur = session_out(db, session)
            if cur["status"] == "completed":
                break
            if cur["needs_speech"]:
                record_speech(db, session, "Let's continue.")
                db.commit()
                cur = session_out(db, session)

            # If the backend offers a Continue action chip (e.g. "No final questions — let's continue!"),
            # clicking that exact chip MUST close or advance without rewinding substep or adding attempts!
            continue_chips = [a for a in (cur.get("actions") or []) if "continue" in a.lower() or "move on" in a.lower()]
            if continue_chips and cur["active_substep"] == "summary_check":
                chip = continue_chips[0]
                before_attempts = int(session.move_attempts or 0)
                _bundle, out = drive_turn(
                    db,
                    session,
                    answer=chip,
                    passed=False,
                    fast_open=fast_open,
                    reply="All done here!",
                )
                assert int(session.move_attempts or 0) <= before_attempts, (
                    f"Clicking offered chip {chip!r} on {btype} (fast_open={fast_open}) penalized move_attempts!"
                )
                assert out["status"] == "completed" or out["step"] > 0, (
                    f"Clicking offered Continue chip {chip!r} on {btype} (fast_open={fast_open}) "
                    f"failed to close! substep={out['active_substep']!r}"
                )
                break

            substep = str(cur["active_substep"] or "")
            state = dict(session.active_block_state or {})
            answer = passing_answer_for(btype, substep, state)
            drive_turn(db, session, answer=answer, passed=True, fast_open=fast_open)
            _assert_substep_legal(db, session, node)

        assert session.status == "completed"
    finally:
        db.close()


def test_mcq_fast_open_last_block_and_reveal_never_trap_continue_button() -> None:
    """Explicit regression test for the reproduced mcq + fast_open Continue-button trap."""
    for pass_mode in (True, False):
        db, _student, _goal, node, session = open_test_session(
            [make_authored_block("mcq", block_id="blk_mcq_trap")],
            fast_open=True,
        )
        try:
            for _ in range(5):
                cur = session_out(db, session)
                if cur["status"] == "completed":
                    break
                substep = str(cur["active_substep"] or "")
                ans = passing_answer_for("mcq", substep) if pass_mode else wrong_answer_for("mcq", substep)
                _b, out = drive_turn(db, session, answer=ans, passed=pass_mode, fast_open=True)
                _assert_substep_legal(db, session, node)
                assert out["active_substep"] != "summary_check"
            assert session.status == "completed", f"mcq fast_open (pass_mode={pass_mode}) did not close cleanly"
        finally:
            db.close()


@pytest.mark.parametrize("btype", ["curiosity", "explanation"])
@pytest.mark.parametrize("fast_open", [False, True], ids=["standard", "fast_open"])
def test_participation_blocks_never_pollute_mastery_status(btype: str, fast_open: bool) -> None:
    """curiosity and explanation stay unassessed and never overwrite an earlier known mastery state."""
    db, student, _goal, node, session = open_test_session(
        [make_authored_block(btype, block_id=f"blk_{btype}_part")],
        fast_open=fast_open,
    )
    try:
        # Seed prior known mastery on this KC before completing the participation-only session.
        db.add(KcState(student_id=student.id, kc_id=node.id, status="known", stability=4.0))
        db.commit()

        for _ in range(10):
            cur = session_out(db, session)
            if cur["status"] == "completed":
                break
            if cur["needs_speech"]:
                record_speech(db, session, "Let's explore!")
                db.commit()
                cur = session_out(db, session)
            substep = str(cur["active_substep"] or "")
            ans = wrong_answer_for(btype, substep) if substep != "summary_check" else "No final questions — let's continue!"
            drive_turn(db, session, answer=ans, passed=False, fast_open=fast_open)

        assert session.status == "completed"
        assert session.verdict == "unassessed"
        state_row = db.query(KcState).filter_by(student_id=student.id, kc_id=node.id).one()
        assert state_row.status == "known", f"{btype} overwrote prior known status to {state_row.status!r}"
        for row in session.block_results or []:
            assert row.get("outcome") == "unassessed"
    finally:
        db.close()


def test_fast_open_final_retry_miss_on_addressed_answer_reveals_not_passes() -> None:
    """A keyword-overlapping wrong answer at retry cap under fast_open must reveal (fragile), not pass."""
    from app.kc_loop import forecast_this_turn, resolve_block_turn
    from app.models import default_kc_tutor_config

    cfg = {**default_kc_tutor_config(), "opt_in_summary_check": True, "interactive_stage_choices": True}
    block = make_authored_block("retrieval_check", block_id="blk_ret_cap")
    state = {"substep": "elaborate_why", "fast_open": True}
    # Answer echoes keywords ("leaves", "chlorophyll") so addressed=True via literal overlap,
    # while the model judges it incorrect (decision="stay", substep_passed=False) on the final retry.
    wrong_overlap = "Leaves use chlorophyll to freeze roots at night."

    fc = forecast_this_turn(
        blocks=[block],
        step=0,
        active_block_state=dict(state),
        block_results=[],
        answer=wrong_overlap,
        cfg=cfg,
        goal=None,
        stored_rubric=[],
        move_attempts=2,
        hint_tier="scaffold",
        reveals=0,
        enrichment_turns=0,
    )
    assert fc.depends_on_model is True
    assert fc.if_correct is not None and fc.if_correct.revealed is False
    assert fc.if_not is not None and fc.if_not.revealed is True

    res = resolve_block_turn(
        decision="stay",
        substep_passed=False,
        block_complete=False,
        rubric_met=[],
        stored_rubric=[],
        matched_wrong="",
        blocks=[block],
        step=0,
        active_block_state=dict(state),
        block_results=[],
        move_attempts=2,
        hint_tier="scaffold",
        reveals=0,
        enrichment_turns=0,
        cfg=cfg,
        goal=None,
        last_misconception="",
        answer=wrong_overlap,
    )
    assert res.unit_complete is True
    assert res.reveals == 1
    assert res.block_results[-1]["outcome"] == "revealed"
