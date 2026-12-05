"""Phase P3 (DFA-12) E2E TDD tests: Parent Milestone Celebrations, Household Sibling Co-Op & Teacher Privacy."""

from __future__ import annotations

import json
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.database import SessionLocal, engine
from app.main import app
from app.models import KcGoal, KcNode, KcSession, Parent, ParentSessionDigest, ParentStudent, Student

client = TestClient(app)


def test_parent_milestones_household_coop_and_teacher_share_privacy() -> None:
    from app.habit_engine import REVISION_ID_057

    assert len(REVISION_ID_057) <= 32
    schema = inspect(engine)
    digest_cols = {col["name"] for col in schema.get_columns("parent_session_digests")}
    parent_cols = {col["name"] for col in schema.get_columns("parents")}
    assert "milestone_badge" in digest_cols
    assert "household_coop_quest" in parent_cols

    db = SessionLocal()
    try:
        suffix = uuid.uuid4().hex[:6]
        parent = Parent(name=f"Parent {suffix}")
        s1 = Student(slug=f"sib1-{suffix}", display_name="Maya", age=10)
        s2 = Student(slug=f"sib2-{suffix}", display_name="Leo", age=8)
        db.add_all([parent, s1, s2])
        db.flush()
        db.add_all(
            [
                ParentStudent(parent_id=parent.id, student_id=s1.id),
                ParentStudent(parent_id=parent.id, student_id=s2.id),
            ]
        )

        node = KcNode(
            code=f"dfa12-kc-{suffix}",
            title="Fractions on a Number Line",
            core_truth="Equal intervals divide 0 to 1 into unit fractions.",
            blocks=[{"id": "b1", "type": "topic_goal", "data": {"topic": "Fractions", "goal": "Place 1/4"}}],
        )
        db.add(node)
        db.flush()
        goal = KcGoal(
            code=f"dfa12-goal-{suffix}",
            title="Fraction Foundations",
            description="Number lines",
            audience="9-11",
            kind="mastery",
            target_kc_ids=[str(node.id)],
            ready=True,
        )
        db.add(goal)
        db.flush()

        sess = KcSession(
            student_id=s1.id,
            goal_id=goal.id,
            kc_id=node.id,
            recipe="block_walk",
            step=1,
            status="completed",
            scoring_version=2,
            verdict="known",
        )
        db.add(sess)
        db.flush()

        digest = ParentSessionDigest(
            student_id=s1.id,
            session_id=sess.id,
            goal_id=goal.id,
            kc_id=node.id,
            trajectory_state="flourishing",
            summary="Maya mastered Fractions on a Number Line independently.",
            talking_points=["Ask Maya how she splits 0 to 1 into four equal jumps!"],
            milestone_badge={
                "kind": "rhythm_7_day",
                "title": "7-Day Mastery Rhythm!",
                "dinner_prompt": "High-five Maya at dinner — she hit a 7-day learning rhythm!",
            },
        )
        db.add(digest)
        db.commit()
        parent_id = str(parent.id)
        s1_id = str(s1.id)
        goal_id = str(goal.id)
    finally:
        db.close()

    # Configure optional Household Sibling Co-Op Quest
    coop_res = client.post(
        f"/parents/{parent_id}/coop-quest",
        json={"enabled": True, "weekly_target": 6, "reward_note": "Friday family movie night!"},
    )
    assert coop_res.status_code == 200
    coop_body = coop_res.json()
    assert coop_body["enabled"] is True
    assert coop_body["weekly_target"] == 6
    assert "leaderboard" not in json.dumps(coop_body).lower()

    # Verify Parent Co-Pilot summary includes milestone_badge & household_coop_quest
    copilot = client.get(f"/parents/{parent_id}/children/{s1_id}/copilot")
    assert copilot.status_code == 200
    cbody = copilot.json()
    assert cbody["digests"][0]["milestone_badge"]["kind"] == "rhythm_7_day"
    assert cbody["household_coop_quest"]["enabled"] is True

    # Create Teacher Share token and assert strict privacy (zero raw chat, zero household_coop_quest)
    share_create = client.post(
        f"/parents/{parent_id}/children/{s1_id}/teacher-shares",
        json={"course_id": goal_id, "label": "Ms. Rivera", "expires_in_days": 30},
    )
    assert share_create.status_code == 200
    raw_token = share_create.json()["share_token"]

    snap = client.get(f"/teacher/share/{raw_token}")
    assert snap.status_code == 200
    snap_json = json.dumps(snap.json())
    assert "household_coop_quest" not in snap_json
    assert "Friday family movie night!" not in snap_json
    assert "messages" not in snap.json()
