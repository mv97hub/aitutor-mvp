"""Drop visit tables and store only goals courses and item-walk sessions.

Revision ID: 073_goals_only_runtime
Revises: 072_student_memory_logs
Create Date: 2026-12-30
"""

from typing import Sequence, Union

from alembic import op

revision: str = "073_goals_only_runtime"
down_revision: Union[str, Sequence[str], None] = "072_student_memory_logs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table("kc_requirements")
    op.drop_table("kc_visits")
    op.drop_column("kc_goals", "allowed_block_types")
    op.execute("ALTER TABLE kc_goals DROP CONSTRAINT IF EXISTS ck_kc_goals_lesson_format")
    op.execute("UPDATE kc_goals SET lesson_format = 'items'")
    op.execute("ALTER TABLE kc_goals ADD CONSTRAINT ck_kc_goals_lesson_format CHECK (lesson_format IN ('items'))")
    op.execute("ALTER TABLE kc_sessions ALTER COLUMN recipe SET DEFAULT 'item_walk'")
    op.execute("UPDATE kc_sessions SET recipe = 'item_walk' WHERE recipe <> 'item_walk'")


def downgrade() -> None:
    op.execute("ALTER TABLE kc_sessions ALTER COLUMN recipe SET DEFAULT 'block_walk'")
    op.execute("ALTER TABLE kc_goals DROP CONSTRAINT IF EXISTS ck_kc_goals_lesson_format")
    op.execute("ALTER TABLE kc_goals ADD CONSTRAINT ck_kc_goals_lesson_format CHECK (lesson_format IN ('blocks', 'items'))")
    op.execute("ALTER TABLE kc_goals ADD COLUMN allowed_block_types JSON NOT NULL DEFAULT '[]'")
