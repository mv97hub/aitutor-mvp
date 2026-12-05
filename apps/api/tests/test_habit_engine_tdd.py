"""Phase P3 (DFA-10) E2E TDD tests: Habit Engine, Anti-Farming Lock, Shields/Repair, Sleep Chests & Quarantine."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import inspect, select

from app.database import SessionLocal, engine
from app.main import app
from app.models import KcGoal, KcNode, KcState, Student

client = TestClient(app)


def _seed_habit_fixture(db, *, is_test: bool = False) -> tuple[Student, KcGoal, KcNode]:
    suffix = uuid.uuid4().hex[:6]
    student = Student(
        slug=f"dfa10-{suffix}",
        display_name=f"Habit Learner {suffix}",
        age=10,
        is_test=is_test,
    )
    db.add(student)
    db.flush()

    node = KcNode(
        code=f"dfa10-kc-{suffix}",
        title="Water Cycle Basics",
        core_truth="Solar heat evaporates liquid water into vapor that condenses into clouds.",
        prerequisite_codes=[],
        blocks=[
            {
                "id": "b_ret",
                "type": "retrieval_check",
                "data": {
                    "recall_prompt": "What drives evaporation?",
                    "expected_fact": "Solar heat",
                },
            }
        ],
    )
    db.add(node)
    db.flush()

    goal = KcGoal(
        code=f"dfa10-goal-{suffix}",
        title="Earth Systems",
        description="Water cycle",
        audience="9-11",
        kind="mastery",
        target_kc_ids=[str(node.id)],
        ready=True,
    )
    db.add(goal)
    db.commit()
    return student, goal, node


def test_habit_migration_tables_and_anti_farming_lock() -> None:
    from app.habit_engine import (
        REVISION_ID_056,
        record_habit_activity,
    )
    from app.models import LearnerHabitState

    assert len(REVISION_ID_056) <= 32
    schema = inspect(engine)
    assert schema.has_table("learner_habit_state")
    assert schema.has_table("learner_daily_quests")
    assert schema.has_table("sleep_consolidation_chests")

    db = SessionLocal()
    try:
        student, goal, node = _seed_habit_fixture(db)
        now = datetime(2026, 12, 4, 17, 0, tzinfo=timezone.utc)

        # Mark node already Gold-Crown known with fresh RS_k = 1.0 (>= 0.65)
        db.add(
            KcState(
                student_id=student.id,
                kc_id=node.id,
                status="known",
                stability=1.0,
                last_practiced=now - timedelta(hours=2),
                result={"status": "known", "verdict": "known"},
            )
        )
        db.commit()

        # Anti-XP-Farming Lock: replaying fresh Gold node awards 0 Sparks & 0 Quest progress
        farmed = record_habit_activity(
            db,
            student=student,
            event_type="stage_complete",
            goal_id=goal.id,
            kc_id=node.id,
            was_already_fresh_gold=True,
            now=now,
        )
        db.commit()
        assert farmed["sparks_awarded"] == 0
        assert farmed["quest_points_delta"] == 0

        # Genuine decayed warmup pass (RS_k < 0.65 after 10 days) -> completes Bronze Quest & awards Sparks!
        later = now + timedelta(days=10)
        genuine = record_habit_activity(
            db,
            student=student,
            event_type="warmup_pass",
            goal_id=goal.id,
            kc_id=node.id,
            was_already_fresh_gold=False,
            now=later,
        )
        db.commit()
        assert genuine["sparks_awarded"] > 0
        assert genuine["quests"]["bronze"]["completed"] is True
        hstate = db.get(LearnerHabitState, student.id)
        assert hstate is not None
        assert hstate.rhythm_streak_days == 1
    finally:
        db.close()


def test_shield_auto_consume_48h_repair_sleep_chests_and_harness_quarantine() -> None:
    from app.habit_engine import get_habit_summary, plant_sleep_chest, record_habit_activity
    from app.models import LearnerDailyQuest, LearnerHabitState, SleepConsolidationChest

    db = SessionLocal()
    try:
        student, goal, node = _seed_habit_fixture(db)
        day1 = datetime(2026, 12, 1, 17, 0, tzinfo=timezone.utc)

        # Day 1: Forward stage completion -> streak=1, shields=2, plants maturing Sleep Chest
        record_habit_activity(
            db,
            student=student,
            event_type="stage_complete",
            goal_id=goal.id,
            kc_id=node.id,
            now=day1,
        )
        chest = plant_sleep_chest(db, student=student, goal_id=goal.id, kc_id=node.id, now=day1)
        db.add(KcState(student_id=student.id, kc_id=node.id, status="known", stability=0.7, last_practiced=day1))
        db.commit()
        assert chest is not None
        assert chest.status == "maturing"

        # Next morning 07:30 UTC -> Sleep Chest is `ready`, claiming grants 2x Sparks & boosts SS_k!
        next_morning = datetime(2026, 12, 2, 7, 30, tzinfo=timezone.utc)
        summary_morning = get_habit_summary(db, student, now=next_morning)
        db.commit()
        assert summary_morning["days_1_to_7_clean_mode"] is True
        assert len(summary_morning["ready_sleep_chests"]) == 1

        claim_res = client.post(
            f"/kc/tutor/learners/{student.id}/habits/chests/{chest.id}/claim",
            json={"now_iso": next_morning.isoformat()},
        )
        assert claim_res.status_code == 200
        assert claim_res.json()["sparks_awarded"] >= 20

        # Simulate missed Day 3, returning on Day 4 -> consumes 1 shield (`shields == 1`), streak stays intact!
        db.expire_all()
        day4 = datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc)
        res_d4 = record_habit_activity(
            db,
            student=student,
            event_type="stage_complete",
            goal_id=goal.id,
            kc_id=node.id,
            now=day4,
        )
        db.commit()
        assert res_d4["freeze_shields"] == 1
        assert res_d4["rhythm_streak_days"] >= 2

        # Drain remaining shield to 0 and miss Day 5 -> returning on Day 6 sets `repair_eligible == True`
        hstate = db.get(LearnerHabitState, student.id)
        assert hstate is not None
        hstate.freeze_shields = 0
        db.commit()

        day6 = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
        at_risk = get_habit_summary(db, student, now=day6)
        db.commit()
        assert at_risk["repair_eligible"] is True
        prior_streak = res_d4["rhythm_streak_days"]

        rep = client.post(
            f"/kc/tutor/learners/{student.id}/habits/repair",
            json={"now_iso": day6.isoformat()},
        )
        assert rep.status_code == 200
        assert rep.json()["rhythm_streak_days"] >= prior_streak

        # Harness Quarantine: synthetic test student writes 0 rows across all 3 tables!
        synth, s_goal, s_node = _seed_habit_fixture(db, is_test=True)
        record_habit_activity(db, student=synth, event_type="stage_complete", goal_id=s_goal.id, kc_id=s_node.id)
        plant_sleep_chest(db, student=synth, goal_id=s_goal.id, kc_id=s_node.id)
        db.commit()
        assert db.get(LearnerHabitState, synth.id) is None
        assert db.scalar(select(LearnerDailyQuest).where(LearnerDailyQuest.student_id == synth.id)) is None
        assert db.scalar(select(SleepConsolidationChest).where(SleepConsolidationChest.student_id == synth.id)) is None
    finally:
        db.close()
