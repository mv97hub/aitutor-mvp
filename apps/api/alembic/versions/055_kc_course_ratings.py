"""A parent's stars and comment on a published course.

One row per parent per course. Stars are 1 to 5. The comment is optional and
at most 280 characters. Saving again replaces that row.

Revision ID: 055_kc_course_ratings
Revises: 054_kc_run_completed_at
Create Date: 2026-12-04
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "055_kc_course_ratings"
down_revision: Union[str, None] = "054_kc_run_completed_at"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "kc_course_ratings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("goal_id", sa.Uuid(), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=False),
        sa.Column("stars", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("stars >= 1 AND stars <= 5", name="ck_kc_course_ratings_stars"),
        sa.CheckConstraint("char_length(comment) <= 280", name="ck_kc_course_ratings_comment"),
        sa.ForeignKeyConstraint(["goal_id"], ["kc_goals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_id"], ["parents.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("parent_id", "goal_id", name="uq_kc_course_ratings_parent_goal"),
    )
    op.create_index("ix_kc_course_ratings_goal_id", "kc_course_ratings", ["goal_id"])


def downgrade() -> None:
    op.drop_index("ix_kc_course_ratings_goal_id", table_name="kc_course_ratings")
    op.drop_table("kc_course_ratings")
