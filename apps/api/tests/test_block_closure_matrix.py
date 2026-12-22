"""Tier 1: Full-stack parametrized closure matrix across all 11 block types.

Exercises realistic authored blocks through the real ``open_session ->
prompt_for -> apply_decision -> session_out`` stack under both standard mode
(``fast_open=False``) and Stage Studio mode (``fast_open=True``), for both
mid-unit and last-block positions.
"""

from __future__ import annotations

import pytest

from app.kc import apply_decision, record_speech, session_out
from app.kc_loop import SAY_THAT_AGAIN
from app.models import ALL_BLOCK_TYPES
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


def _blocks_for(btype: str, position: str) -> list[dict]:
    primary = make_authored_block(btype, block_id=f"blk_{btype}_0")
    if position == "last":
        return [primary]
    trailing = make_authored_block("retrieval_check", block_id="blk_trailing_1")
    return [primary, trailing]


def _walk_block_to_close(
    db,
    session,
    btype: str,
    *,
    fast_open: bool,
    pass_mode: bool,
    max_turns: int = 12,
) -> tuple[list[tuple[dict, dict]], dict]:
    """Drive step 0 to completion via passing answers or misses until it closes."""
    history: list[tuple[dict, dict]] = []
    for _ in range(max_turns):
        cur = session_out(db, session)
        if cur["status"] == "completed" or cur["step"] > 0:
            return history, cur
        if cur["needs_speech"]:
            record_speech(db, session, "Let's continue to this step.")
            db.commit()
        substep = str(cur["active_substep"] or "")
        state = dict(session.active_block_state or {})
        if btype == "worked_example" and substep == "faded_step" and state.get("revealed_substep"):
            answer = "Okay, show me the solo problem"
            passed = False
        elif substep == "summary_check":
            answer = "No final questions — let's continue!"
            passed = False
        elif pass_mode:
            answer = passing_answer_for(btype, substep, state)
            passed = True
        else:
            # For explanation, pass_mode=False tests reaching the turn cap via confusion/misses.
            answer = wrong_answer_for(btype, substep)
            passed = False
        bundle, out = drive_turn(
            db,
            session,
            answer=answer,
            passed=passed,
            fast_open=fast_open,
        )
        history.append((bundle, out))
        if out["status"] == "completed" or out["step"] > 0:
            return history, out
    raise AssertionError(
        f"Block {btype} (fast_open={fast_open}, pass_mode={pass_mode}) failed to close within {max_turns} turns; "
        f"last substep={session.active_block_state.get('substep')}, attempts={session.move_attempts}"
    )


@pytest.mark.parametrize("btype", ALL_BLOCK_TYPES)
@pytest.mark.parametrize("fast_open", [False, True], ids=["standard", "fast_open"])
@pytest.mark.parametrize("position", ["mid", "last"])
def test_all_blocks_clean_pass_close_full_stack(btype: str, fast_open: bool, position: str) -> None:
    db, _student, _goal, _node, session = open_test_session(_blocks_for(btype, position), fast_open=fast_open)
    try:
        history, final = _walk_block_to_close(db, session, btype, fast_open=fast_open, pass_mode=True)
        assert history, f"{btype} should take at least one turn"
        if position == "last":
            assert final["status"] == "completed"
            assert final["unit_complete"] is True
        else:
            assert final["status"] == "in_progress"
            assert final["step"] == 1
        if fast_open:
            for _bundle, out in history:
                assert out["active_substep"] != "summary_check", (
                    f"{btype} under fast_open must never pause on summary_check"
                )
    finally:
        db.close()


@pytest.mark.parametrize("btype", ALL_BLOCK_TYPES)
@pytest.mark.parametrize("fast_open", [False, True], ids=["standard", "fast_open"])
@pytest.mark.parametrize("position", ["mid", "last"])
def test_all_blocks_max_retry_or_cap_close_full_stack(btype: str, fast_open: bool, position: str) -> None:
    db, _student, _goal, _node, session = open_test_session(_blocks_for(btype, position), fast_open=fast_open)
    try:
        history, final = _walk_block_to_close(db, session, btype, fast_open=fast_open, pass_mode=False)
        assert history
        if position == "last":
            assert final["status"] == "completed"
            assert final["unit_complete"] is True
        else:
            assert final["status"] == "in_progress"
            assert final["step"] == 1
        if fast_open:
            for _bundle, out in history:
                assert out["active_substep"] != "summary_check", (
                    f"{btype} under fast_open must never enter summary_check on reveal/miss"
                )
    finally:
        db.close()


@pytest.mark.parametrize("btype", ALL_BLOCK_TYPES)
@pytest.mark.parametrize("fast_open", [False, True], ids=["standard", "fast_open"])
def test_blank_reply_holds_state_without_closing_on_every_block(btype: str, fast_open: bool) -> None:
    db, _student, _goal, _node, session = open_test_session(_blocks_for(btype, "last"), fast_open=fast_open)
    try:
        before = session_out(db, session)
        before_substep = before["active_substep"]
        before_attempts = int(session.move_attempts or 0)
        out = apply_decision(
            db,
            session,
            {
                "pending_answer": "hello",
                "reply": "   ...   ",
                "decision": "advance",
                "substep_passed": True,
                "block_complete": True,
                "fast_open": fast_open,
            },
        )
        db.commit()
        assert out["reply"] == SAY_THAT_AGAIN
        assert out["status"] == "in_progress"
        assert out["step"] == 0
        assert out["active_substep"] == before_substep
        assert int(session.move_attempts or 0) == before_attempts
    finally:
        db.close()


@pytest.mark.parametrize("confusion_line", ["I don't know", "I'm confused", "I don't get it", "Not sure"])
@pytest.mark.parametrize("fast_open", [False, True], ids=["standard", "fast_open"])
def test_explanation_last_topic_does_not_close_on_confusion(confusion_line: str, fast_open: bool) -> None:
    """A confused child on the last explanation topic must stay for re-explanation, not close immediately."""
    db, _student, _goal, _node, session = open_test_session(
        _blocks_for("explanation", "mid"),
        fast_open=fast_open,
    )
    try:
        # Advance from topic 0 (Denominator) to topic 1 (Numerator, the last topic).
        _b1, first = drive_turn(db, session, answer="Got it - move on", passed=True, fast_open=fast_open)
        assert first["step"] == 0
        assert first["topic_index"] == 1

        # On the last topic, saying "I don't know" / "I'm confused" must NOT close the explanation!
        _b2, confused = drive_turn(
            db,
            session,
            answer=confusion_line,
            passed=False,
            fast_open=fast_open,
            reply="Let me explain the numerator another way with slices of pie.",
        )
        assert confused["step"] == 0, f"Explanation closed prematurely on {confusion_line!r}"
        assert confused["status"] == "in_progress"
        assert confused["topic_index"] == 1

        # Saying "Got it - move on" afterwards still closes cleanly into the next block.
        _b3, closed = drive_turn(db, session, answer="Got it - move on", passed=True, fast_open=fast_open)
        assert closed["step"] == 1
    finally:
        db.close()
