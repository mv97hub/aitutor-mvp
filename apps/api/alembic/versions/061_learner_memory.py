"""Learner memory columns and the Wonder Jar table.

Revision ID: 061_learner_memory
Revises: 060_kc_learning_items
Create Date: 2026-12-20
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "061_learner_memory"
down_revision: Union[str, Sequence[str], None] = "060_kc_learning_items"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "learner_course_state",
        sa.Column("course_summary", sa.JSON(), nullable=False, server_default="{}"),
    )
    op.add_column(
        "student_educational_state",
        sa.Column("learner_memory", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.create_table(
        "learner_curiosity_nodes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("goal_id", sa.Uuid(), nullable=False),
        sa.Column("kc_id", sa.Uuid(), nullable=True),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="saved"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("explored_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("source IN ('child', 'tutor')", name="ck_learner_curiosity_nodes_source"),
        sa.CheckConstraint(
            "status IN ('saved', 'explored', 'dismissed')",
            name="ck_learner_curiosity_nodes_status",
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["goal_id"], ["kc_goals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["kc_id"], ["kc_nodes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["session_id"], ["kc_sessions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learner_curiosity_nodes_student_id", "learner_curiosity_nodes", ["student_id"])


def downgrade() -> None:
    op.drop_index("ix_learner_curiosity_nodes_student_id", table_name="learner_curiosity_nodes")
    op.drop_table("learner_curiosity_nodes")
    op.drop_column("student_educational_state", "learner_memory")
    op.drop_column("learner_course_state", "course_summary")
