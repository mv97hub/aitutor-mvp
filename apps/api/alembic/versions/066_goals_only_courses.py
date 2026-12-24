"""Store every course as learning goals.

Revision ID: 066_goals_only_courses
Revises: 065_kc_message_diagram
Create Date: 2026-12-24
"""

from typing import Sequence, Union

from alembic import op

revision: str = "066_goals_only_courses"
down_revision: Union[str, Sequence[str], None] = "065_kc_message_diagram"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE kc_goals ALTER COLUMN lesson_format SET DEFAULT 'items'")
    op.execute("UPDATE kc_goals SET lesson_format = 'items' WHERE lesson_format = 'blocks'")


def downgrade() -> None:
    op.execute("ALTER TABLE kc_goals ALTER COLUMN lesson_format SET DEFAULT 'blocks'")
