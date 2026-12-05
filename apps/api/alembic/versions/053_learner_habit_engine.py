"""Learner Habit Engine: CURR Markov state, Freeze Shields, 3 Daily Quests & Sleep Chests (DFA-10).

Revision ID: 053_learner_habit_engine
Revises: 052_kc_goals_parent_courses
Create Date: 2026-12-04
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "053_learner_habit_engine"  # 24 chars <= 32
down_revision: Union[str, Sequence[str], None] = "052_kc_goals_parent_courses"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "learner_habit_state",
        sa.Column("student_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="UTC"),
        sa.Column("markov_state", sa.String(24), nullable=False, server_default="new"),
        sa.Column("rhythm_streak_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("longest_streak_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_active_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("prior_streak_before_break", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_qualified_date", sa.Date(), nullable=True),
        sa.Column("freeze_shields", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("repair_eligible_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sparks_balance", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unlocked_cosmetics", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("monthly_badges", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "markov_state IN ('new', 'current', 'at_risk_wau', 'reactivated', 'resurrected', 'dormant')",
            name="ck_learner_habit_state_markov",
        ),
        sa.CheckConstraint(
            "freeze_shields >= 0 AND freeze_shields <= 2",
            name="ck_learner_habit_state_shields",
        ),
        sa.CheckConstraint(
            "sparks_balance >= 0",
            name="ck_learner_habit_state_sparks",
        ),
    )

    op.create_table(
        "learner_daily_quests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("student_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("quests_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("daily_done_celebrated", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("quest_points_earned", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("student_id", "local_date", name="uq_learner_daily_quests_student_date"),
    )
    op.create_index("ix_learner_daily_quests_student_date", "learner_daily_quests", ["student_id", "local_date"])

    op.create_table(
        "sleep_consolidation_chests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("student_id", sa.Uuid(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("goal_id", sa.Uuid(), sa.ForeignKey("kc_goals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kc_id", sa.Uuid(), sa.ForeignKey("kc_nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="maturing"),
        sa.Column("unlocks_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('maturing', 'ready', 'claimed', 'expired')",
            name="ck_sleep_consolidation_chests_status",
        ),
    )
    op.create_index(
        "ix_sleep_consolidation_chests_student_status",
        "sleep_consolidation_chests",
        ["student_id", "status"],
    )


def downgrade() -> None:
    op.drop_index("ix_sleep_consolidation_chests_student_status", table_name="sleep_consolidation_chests")
    op.drop_table("sleep_consolidation_chests")
    op.drop_index("ix_learner_daily_quests_student_date", table_name="learner_daily_quests")
    op.drop_table("learner_daily_quests")
    op.drop_table("learner_habit_state")
