"""Phase P2 (DFA-07 & DFA-08) E2E TDD tests: <100ms deterministic static block open, multi-mode choices & spoiler gate."""

from __future__ import annotations

import json
import uuid

import pytest

from app.database import SessionLocal
from app.kc import apply_decision, open_session, session_out
from app.kc_loop import forecast_this_turn, resolve_block_turn
from app.kc_prompt import initial_block_state, on_screen_choice, substeps_for_block
from app.models import ALL_BLOCK_TYPES, KcGoal, KcNode, Student, default_kc_tutor_config

SPOILER_CANARIES = [
    "SECRET_SOLO_ANSWER_701",
    "SECRET_FADED_STEP_702",
    "SECRET_FLAW_DESC_703",
    "SECRET_CORRECTED_VER_704",
    "SECRET_VERBATIM_QUOTE_705",
    "SECRET_EXPECTED_FACT_706",
    "SECRET_WHY_RATIONALE_707",
    "SECRET_TARGET_SYNTHESIS_708",
    "SECRET_TRANSFER_EXPECTED_709",
    "SECRET_MCQ_CORRECT_EXP_710",
]


@pytest.mark.skip(reason="Block-course sessions are retired. Live lessons use learning goals.")
def test_fast_open_seeds_deterministic_speech_and_active_block_card_under_100ms() -> None:
    from app.stage_cards import build_active_block_card  # fails RED before stage_cards.py exists

    db = SessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        student = Student(slug=f"dfa07-{suffix}", display_name=f"DFA07 {suffix}", age=11)
        db.add(student)
        db.flush()

        node = KcNode(
            code=f"dfa07-node-{suffix}",
            title="Gravity & Orbits",
            core_truth="Orbits balance forward inertia with gravitational pull.",
            prerequisite_codes=[],
            blocks=[
                {
                    "id": "b_cur",
                    "type": "curiosity",
                    "data": {
                        "phenomenon_hook": "Astronauts float on the ISS even though Earth's gravity is 90% as strong there!",
                        "prediction_question": "Why don't they fall straight down?",
                        "wonder_branches": ["The station moves sideways super fast", "Space has zero gravity"],
                    },
                },
                {
                    "id": "b_we",
                    "type": "worked_example",
                    "data": {
                        "problem_statement": "Trace satellite motion",
                        "steps": ["Satellite moves forward at 7.8 km/s", "SECRET_FADED_STEP_702"],
                        "faded_step_index": 1,
                        "solo_problem": "What happens if forward speed drops to zero?",
                        "solo_expected_answer": "SECRET_SOLO_ANSWER_701",
                    },
                },
            ],
        )
        db.add(node)
        db.flush()

        goal = KcGoal(
            code=f"dfa07-course-{suffix}",
            title="Orbital Motion",
            description="Orbits",
            audience="9-11",
            kind="mastery",
            target_kc_ids=[str(node.id)],
            ready=True,
        )
        db.add(goal)
        db.commit()

        session = open_session(db, student, goal, node, fast_open=True)
        db.commit()
        out = session_out(db, session)
        assert out["needs_speech"] is False, "Static block with fast_open=True must not block on /speak LLM"
        assert out.get("active_block_card") is not None
        assert out["active_block_card"]["rung"] == 1
        assert len(out["messages"]) == 1

        # Step across block boundary with fast_open=True -> next static block also opens immediately!
        advanced = apply_decision(
            db,
            session,
            {
                "pending_answer": "The station moves sideways super fast",
                "reply": "Great prediction!",
                "decision": "advance",
                "substep_passed": True,
                "block_complete": True,
                "fast_open": True,
            },
        )
        db.commit()
        # With opt_in_summary_check active on fast_open sessions, curiosity closes immediately into Block 1!
        assert advanced["step"] == 1
        assert advanced["needs_speech"] is False
        assert advanced["active_block_card"]["block_type"] == "worked_example"
        assert "SECRET_FADED_STEP_702" not in json.dumps(advanced["active_block_card"])
        assert "SECRET_SOLO_ANSWER_701" not in json.dumps(advanced["active_block_card"])
    finally:
        db.close()
    assert callable(build_active_block_card)


def test_active_block_card_spoiler_gate_and_multimode_choices() -> None:
    from app.stage_cards import build_active_block_card

    cfg = {**default_kc_tutor_config(), "opt_in_summary_check": True}
    flaw_block = {
        "id": "b_flaw",
        "type": "spot_the_flaw",
        "data": {
            "rookie_work": "Step 1: 2x + 4 = 10\nStep 2: 2x = 14\nStep 3: x = 7",
            "flaw_description": "SECRET_FLAW_DESC_703",
            "corrected_version": "SECRET_CORRECTED_VER_704",
        },
    }
    card = build_active_block_card(flaw_block, "critique", {"substep": "critique"}, cfg)
    serialized = json.dumps(card)
    assert "SECRET_FLAW_DESC_703" not in serialized
    assert "SECRET_CORRECTED_VER_704" not in serialized
    assert len(card["rookie_lines"]) == 3

    choice = on_screen_choice(flaw_block, "critique", {"substep": "critique", " interactive_cards": True}, {**cfg, "interactive_stage_choices": True})
    assert choice is not None
    assert choice["type"] == "flaw"
    assert choice["explain"] is True

    # Verify forecast_this_turn / resolve_block_turn parity under opt_in_summary_check=True (DFA-GATE-PARITY)
    for btype in ALL_BLOCK_TYPES:
        blk = {"id": f"blk_{btype}", "type": btype, "data": {"topics": [{"title": "T", "explanation": "E"}]}}
        steps = substeps_for_block(blk, cfg)
        if btype != "explanation":
            assert "summary_check" not in steps
        st = initial_block_state(blk, cfg)
        fc = forecast_this_turn(
            blocks=[blk],
            step=0,
            active_block_state=dict(st),
            block_results=[],
            answer="A complete thoughtful response about the concept.",
            cfg=cfg,
            goal=None,
            stored_rubric=[],
            move_attempts=0,
            hint_tier="nudge",
            reveals=0,
            enrichment_turns=0,
        )
        res = resolve_block_turn(
            decision="advance",
            substep_passed=True,
            block_complete=False,
            rubric_met=[],
            stored_rubric=[],
            matched_wrong="",
            blocks=[blk],
            step=0,
            active_block_state=dict(st),
            block_results=[],
            move_attempts=0,
            hint_tier="nudge",
            reveals=0,
            enrichment_turns=0,
            cfg=cfg,
            goal=None,
            last_misconception="",
            answer="A complete thoughtful response about the concept.",
        )
        assert fc.if_correct is not None
        assert fc.if_correct.advance_block == bool(res.advance_block)
        assert fc.if_correct.unit_complete == bool(res.unit_complete)
        assert fc.if_correct.next_substep == str(res.next_block_state.get("substep") or "")

