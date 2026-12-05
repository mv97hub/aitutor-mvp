"""Parent Co-Pilot milestone celebrations & optional Household Sibling Co-Op Quests (DFA-12).

Revision ID: 054_parent_habit_milestones
Revises: 053_learner_habit_engine
Create Date: 2026-12-04
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "054_parent_habit_milestones"  # 27 chars <= 32
down_revision: Union[str, Sequence[str], None] = "053_learner_habit_engine"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("parent_session_digests", sa.Column("milestone_badge", sa.JSON(), nullable=True))
    op.add_column("parents", sa.Column("household_coop_quest", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("parents", "household_coop_quest")
    op.drop_column("parent_session_digests", "milestone_badge")
