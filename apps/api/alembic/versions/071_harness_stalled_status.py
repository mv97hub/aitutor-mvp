"""Allow a harness run to be marked stalled when the lesson loop stops.

Revision ID: 071_harness_stalled_status
Revises: 070_course_map_outlines
Create Date: 2026-12-27
"""

from typing import Sequence, Union

from alembic import op

revision: str = "071_harness_stalled_status"
down_revision: Union[str, Sequence[str], None] = "070_course_map_outlines"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("ck_harness_runs_status", "harness_runs", type_="check")
    op.create_check_constraint(
        "ck_harness_runs_status",
        "harness_runs",
        "status IN ('queued', 'running', 'paused', 'stalled', 'completed', 'cancelled')",
    )


def downgrade() -> None:
    op.execute("UPDATE harness_runs SET status = 'paused' WHERE status = 'stalled'")
    op.drop_constraint("ck_harness_runs_status", "harness_runs", type_="check")
    op.create_check_constraint(
        "ck_harness_runs_status",
        "harness_runs",
        "status IN ('queued', 'running', 'paused', 'completed', 'cancelled')",
    )
