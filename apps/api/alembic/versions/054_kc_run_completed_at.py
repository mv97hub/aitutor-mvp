"""When a course start finished.

completed_at stays null until every target lesson on that run is settled.
A restart inserts a new row and leaves the old stamp in place. The backfill
covers children who are finished today: their latest run gets the latest
session time, and older runs stay empty.

Revision ID: 054_kc_run_completed_at
Revises: 053_kc_session_overlay
Create Date: 2026-12-04
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.run_completion import BACKFILL_COMPLETED_RUNS_SQL

revision: str = "054_kc_run_completed_at"
down_revision: Union[str, None] = "053_kc_session_overlay"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "kc_course_runs",
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(BACKFILL_COMPLETED_RUNS_SQL)


def downgrade() -> None:
    op.drop_column("kc_course_runs", "completed_at")
