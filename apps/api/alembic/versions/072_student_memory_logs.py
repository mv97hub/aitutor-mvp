"""Reset student memory to the two five-type logs.

Revision ID: 072_student_memory_logs
Revises: 071_harness_stalled_status
Create Date: 2026-12-29
"""

from typing import Sequence, Union

from alembic import op

revision: str = "072_student_memory_logs"
down_revision: Union[str, Sequence[str], None] = "071_harness_stalled_status"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("UPDATE kc_sessions SET learner_model = '[]'::json, frozen_tutor_note = ''")
    op.execute("UPDATE student_educational_state SET learner_memory = '[]'::json")
    op.execute(
        "UPDATE learner_course_state SET course_summary = (course_summary::jsonb - 'notes')::json"
    )
    op.alter_column("kc_sessions", "learner_model", server_default="[]")


def downgrade() -> None:
    op.alter_column("kc_sessions", "learner_model", server_default="{}")
