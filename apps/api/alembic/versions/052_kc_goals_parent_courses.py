"""Parent-made courses: who started a KC course, and when it was first published.

Revision ID: 052_kc_goals_parent_courses
Revises: 051_kc_sessions_affect_enum
Create Date: 2026-12-03

Both columns are nullable and are not backfilled. A course that was ready before
this revision keeps a blank published_at, because the date it went live was
never stored.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "052_kc_goals_parent_courses"
down_revision: Union[str, Sequence[str], None] = "051_kc_sessions_affect_enum"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("kc_goals", sa.Column("created_by_parent_id", sa.Uuid(), nullable=True))
    op.add_column("kc_goals", sa.Column("published_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key(
        "fk_kc_goals_created_by_parent_id",
        "kc_goals",
        "parents",
        ["created_by_parent_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_kc_goals_created_by_parent_id", "kc_goals", ["created_by_parent_id"])


def downgrade() -> None:
    op.drop_index("ix_kc_goals_created_by_parent_id", table_name="kc_goals")
    op.drop_constraint("fk_kc_goals_created_by_parent_id", "kc_goals", type_="foreignkey")
    op.drop_column("kc_goals", "published_at")
    op.drop_column("kc_goals", "created_by_parent_id")
