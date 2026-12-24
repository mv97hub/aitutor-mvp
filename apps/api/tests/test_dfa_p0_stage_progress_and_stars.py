"""Phase P0 (DFA-02) E2E TDD tests: substep stage progress & fast-track star parity."""

from __future__ import annotations

import uuid

import pytest

from app.block_score import freeze_requirements, requirement_star_unit
from app.database import SessionLocal
from app.kc import _session_block_progress, open_session
from app.learn_stars import STAR_FIRST_TRY, STAR_PER_BLOCK, STAR_PER_TOPIC, STAR_ZERO_REVEAL, stars_from_units
from app.models import KcGoal, KcNode, Student, default_kc_tutor_config


def _seed_multi_substep_stage(db) -> tuple[Student, KcGoal, KcNode]:
    suffix = uuid.uuid4().hex[:6]
    student = Student(slug=f"p0-learner-{suffix}", display_name=f"P0 Learner {suffix}", age=11)
    db.add(student)
    db.flush()

    node = KcNode(
        code=f"dfa-p0-node-{suffix}",
        title="Solving Two-Step Equations",
        core_truth="Undo addition or subtraction before undoing multiplication or division.",
        prerequisite_codes=[],
        blocks=[
            {
                "id": "blk_we",
                "type": "worked_example",
                "data": {
                    "problem_statement": "Solve 2x + 3 = 11",
                    "steps": ["Subtract 3 from both sides: 2x = 8", "Divide both sides by 2: x = 4"],
                    "faded_step_index": 1,
                    "solo_problem": "Solve 3x + 4 = 19",
                    "solo_expected_answer": "x = 5",
                },
            },
            {
                "id": "blk_mcq",
                "type": "mcq",
                "data": {
                    "mode": "static",
                    "question_stem": "Which operation do you undo first in 5x - 2 = 13?",
                    "choices": [
                        {"id": "a", "text": "Add 2 to both sides", "is_correct": True},
                        {"id": "b", "text": "Divide by 5 first", "is_correct": False},
                    ],
                },
            },
        ],
    )
    db.add(node)
    db.flush()

    goal = KcGoal(
        code=f"dfa-p0-course-{suffix}",
        title=f"Algebra Quest {suffix}",
        description="Linear equations.",
        audience="9-11",
        kind="mastery",
        target_kc_ids=[str(node.id)],
        ready=True,
    )
    db.add(goal)
    db.commit()
    return student, goal, node


@pytest.mark.skip(reason="Block-course sessions are retired. Live lessons use learning goals.")
def test_substep_granular_stage_progress_advances_within_block() -> None:
    db = SessionLocal()
    try:
        student, goal, node = _seed_multi_substep_stage(db)
        session = open_session(db, student, goal, node)
        db.commit()

        initial = _session_block_progress(node, session)
        assert initial["requirements_done"] == 0
        assert initial["requirements_total"] == 3  # faded_step + solo_solve + mcq:choice
        assert initial["stage_completion_pct"] == 8  # endowed progress on stage open
        assert initial["fast_tracked_count"] == 0

        # Simulate sealing substep 1 (`faded_step`) while still inside Block 0 (`solo_solve`)
        cfg = default_kc_tutor_config()
        reqs = freeze_requirements(node.blocks[0], cfg)
        reqs[0]["observation"] = "independent"
        reqs[0]["attempts"] = 1
        session.active_block_state = {
            **(session.active_block_state or {}),
            "substep": "solo_solve",
            "requirements": reqs,
        }
        mid = _session_block_progress(node, session)
        assert mid["completed_blocks"] == 0
        assert mid["requirements_done"] == 1
        assert mid["stage_completion_pct"] > 8
        assert mid["stage_completion_pct"] < 100
    finally:
        db.close()


@pytest.mark.skip(reason="Block-course sessions are retired. Live lessons use learning goals.")
def test_fast_tracked_blocks_earn_full_block_stars_and_report_titles() -> None:
    db = SessionLocal()
    try:
        student, goal, node = _seed_multi_substep_stage(db)
        session = open_session(db, student, goal, node)
        cfg = default_kc_tutor_config()
        reqs = freeze_requirements(node.blocks[0], cfg)
        for r in reqs:
            r["observation"] = "independent"
            r["attempts"] = 1
        session.block_results = [
            {
                "id": "blk_we",
                "block_id": "blk_we",
                "block_type": "worked_example",
                "outcome": "passed",
                "verdict": "known",
                "attempts": 1,
                "passed_on_first_try": True,
                "requirements": reqs,
            },
            {
                "id": "blk_mcq",
                "block_id": "blk_mcq",
                "block_type": "mcq",
                "outcome": "fast_tracked",
                "attempts": 0,
            },
        ]
        session.status = "completed"
        session.verdict = "known"
        db.commit()

        prog = _session_block_progress(node, session)
        assert prog["stage_completion_pct"] == 100
        assert prog["fast_tracked_count"] == 1
        assert len(prog["fast_tracked_block_titles"]) == 1

        unit = requirement_star_unit(
            "completed",
            session.block_results,
            reveals=0,
            scoring_version=session.scoring_version,
        )
        assert unit["completed_blocks"] == 2
        assert unit["mastery"] == "known"
        roll = stars_from_units([unit])
        expected_stars = 2 * STAR_PER_BLOCK + 1 * STAR_FIRST_TRY + STAR_PER_TOPIC + STAR_ZERO_REVEAL
        assert roll["stars"] == expected_stars
    finally:
        db.close()

