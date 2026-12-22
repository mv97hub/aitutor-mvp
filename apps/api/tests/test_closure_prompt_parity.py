"""Tier 2: Strict prompt-forecast-loop parity gate across all 11 block types.

Ensures ``prompt_for()`` (which builds the LLM system prompt and forecasts the
turn) sees the EXACT same effective config (including ``fast_open`` /
``opt_in_summary_check``) and closure outcome as ``apply_decision()``.
"""

from __future__ import annotations

import pytest

from app.kc import record_speech, session_out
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

SUMMARY_INVITE_PHRASE = "do you have a question for me before we finish?"


def _advance_to_final_task_substep(db, session, btype: str, *, fast_open: bool) -> dict:
    """Walk multi-step blocks cleanly to their final task substep so we can test the closing turn."""
    for _ in range(8):
        cur = session_out(db, session)
        assert cur["status"] == "in_progress" and cur["step"] == 0
        if cur["needs_speech"]:
            record_speech(db, session, "Let's work through this part.")
            db.commit()
        substep = str(cur["active_substep"] or "")
        state = dict(session.active_block_state or {})

        if btype == "explanation":
            if int(state.get("topic_index") or 0) >= 1:
                return cur
            drive_turn(db, session, answer="Got it - move on", passed=True, fast_open=fast_open)
            continue
        if btype == "socratic":
            if substep == "counterexample_probe" and int(state.get("probe_turns") or 0) >= 1:
                return cur
            drive_turn(
                db,
                session,
                answer=passing_answer_for(btype, substep, state),
                passed=True,
                fast_open=fast_open,
            )
            continue

        final_substeps = {
            "curiosity": "hook_and_predict",
            "topic_goal": "main",
            "mcq": "choice",
            "case_study": "transfer",
            "worked_example": "solo_solve",
            "spot_the_flaw": "critique",
            "retrieval_check": "elaborate_why",
            "passage_ela": "craft_or_inference",
            "teach_back": "peer_follow_up",
        }
        if substep == final_substeps[btype]:
            return cur
        drive_turn(
            db,
            session,
            answer=passing_answer_for(btype, substep, state),
            passed=True,
            fast_open=fast_open,
        )
    raise AssertionError(f"Could not reach final substep for {btype}")


@pytest.mark.parametrize("btype", ALL_BLOCK_TYPES)
@pytest.mark.parametrize("fast_open", [False, True], ids=["standard", "fast_open"])
def test_last_block_closing_prompt_matches_loop_resolution(btype: str, fast_open: bool) -> None:
    """When apply_decision() completes the unit on the closing turn, prompt_for() MUST NOT ask for summary_check."""
    db, _student, _goal, _node, session = open_test_session(
        [make_authored_block(btype, block_id=f"blk_{btype}_last")],
        fast_open=fast_open,
    )
    try:
        _advance_to_final_task_substep(db, session, btype, fast_open=fast_open)
        cur = session_out(db, session)
        substep = str(cur["active_substep"] or "")
        state = dict(session.active_block_state or {})
        answer = passing_answer_for(btype, substep, state)

        bundle, out = drive_turn(
            db,
            session,
            answer=answer,
            passed=True,
            fast_open=fast_open,
            reply="Great job wrapping that up!",
        )
        prompt_lower = bundle["system_prompt"].lower()

        if fast_open:
            assert out["status"] == "completed", f"{btype} last block under fast_open must complete immediately"
            assert out["unit_complete"] is True
            assert SUMMARY_INVITE_PHRASE not in prompt_lower, (
                f"Prompt/loop desync on {btype} (fast_open=True, last block): "
                "loop completed the unit, but prompt_for() still told the LLM to ask the summary_check question!"
            )
        else:
            # In standard mode, blocks that enter summary_check must stay, and blocks that close directly
            # (explanation, worked_example, passage_ela) must NOT ask the summary_check question.
            if out["status"] == "completed":
                assert SUMMARY_INVITE_PHRASE not in prompt_lower, (
                    f"Prompt/loop desync on {btype} (standard, last block): completed unit while asking summary question"
                )
            else:
                assert out["active_substep"] == "summary_check"
                assert SUMMARY_INVITE_PHRASE in prompt_lower
    finally:
        db.close()


@pytest.mark.parametrize("btype", ALL_BLOCK_TYPES)
def test_mid_block_reveal_under_fast_open_prompt_matches_loop(btype: str) -> None:
    """On fast_open mid-unit reveal at retry cap, loop advances immediately and prompt must NOT ask summary_check."""
    if btype == "explanation":
        pytest.skip("explanation has no retry-cap reveal; covered in Tier 1")
    db, _student, _goal, _node, session = open_test_session(
        [
            make_authored_block(btype, block_id=f"blk_{btype}_mid"),
            make_authored_block("retrieval_check", block_id="blk_next_1"),
        ],
        fast_open=True,
    )
    try:
        _advance_to_final_task_substep(db, session, btype, fast_open=True)
        for _ in range(6):
            cur = session_out(db, session)
            if cur["step"] > 0:
                break
            substep = str(cur["active_substep"] or "")
            wrong = wrong_answer_for(btype, substep)
            bundle, out = drive_turn(
                db,
                session,
                answer=wrong,
                passed=False,
                fast_open=True,
                reply="Here is the key idea so we can move forward.",
            )
            if out["step"] > 0:
                assert SUMMARY_INVITE_PHRASE not in bundle["system_prompt"].lower(), (
                    f"Prompt/loop desync on {btype} (fast_open=True, mid-unit reveal): "
                    "loop advanced to next block while prompt_for() asked the summary_check question!"
                )
                return
        raise AssertionError(f"{btype} did not reach mid-unit reveal advance under fast_open within 6 tries")
    finally:
        db.close()
