"""Drop visit tables and store only goals courses and item-walk sessions.

Revision ID: 073_goals_only_runtime
Revises: 072_student_memory_logs
Create Date: 2026-12-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "073_goals_only_runtime"
down_revision: Union[str, Sequence[str], None] = "072_student_memory_logs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("DROP TABLE IF EXISTS kc_requirements")
    op.execute("DROP TABLE IF EXISTS kc_visits")
    op.execute("ALTER TABLE kc_goals DROP COLUMN IF EXISTS allowed_block_types")
    op.execute("ALTER TABLE kc_goals DROP CONSTRAINT IF EXISTS ck_kc_goals_lesson_format")
    op.execute("UPDATE kc_goals SET lesson_format = 'items'")
    op.execute("ALTER TABLE kc_goals ADD CONSTRAINT ck_kc_goals_lesson_format CHECK (lesson_format IN ('items'))")
    op.execute("ALTER TABLE kc_sessions ALTER COLUMN recipe SET DEFAULT 'item_walk'")
    op.execute("UPDATE kc_sessions SET recipe = 'item_walk' WHERE recipe <> 'item_walk'")


def downgrade() -> None:
    op.execute("ALTER TABLE kc_sessions ALTER COLUMN recipe SET DEFAULT 'block_walk'")
    op.execute("ALTER TABLE kc_goals DROP CONSTRAINT IF EXISTS ck_kc_goals_lesson_format")
    op.execute("ALTER TABLE kc_goals ADD CONSTRAINT ck_kc_goals_lesson_format CHECK (lesson_format IN ('blocks', 'items'))")
    op.execute("ALTER TABLE kc_goals ADD COLUMN IF NOT EXISTS allowed_block_types JSON NOT NULL DEFAULT '[]'")
    op.create_table(
        "kc_visits",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("course_run_id", sa.Uuid(), sa.ForeignKey("kc_course_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("block_id", sa.String(length=80), nullable=False),
        sa.Column("block_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("status IN ('open', 'finished')", name="ck_kc_visits_status"),
    )
    op.create_index("ix_kc_visits_session_id", "kc_visits", ["session_id"])
    op.create_table(
        "kc_requirements",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("visit_id", sa.Uuid(), sa.ForeignKey("kc_visits.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("kc_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requirement_key", sa.String(length=80), nullable=False),
        sa.Column("label", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("observation", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("gave_up", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("ordinal", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint("role IN ('assessed', 'participation')", name="ck_kc_requirements_role"),
        sa.CheckConstraint(
            "observation IN ('open', 'insufficient', 'assisted', 'independent', 'participated')",
            name="ck_kc_requirements_observation",
        ),
    )
    op.create_index("ix_kc_requirements_visit_id", "kc_requirements", ["visit_id"])
    op.create_index("ix_kc_requirements_session_id", "kc_requirements", ["session_id"])
