"""Session levers for one open child chat.

The column defaults to an empty object. A chat stores a lever only after it
moves. Existing sessions stay empty, so they keep reading My Settings and the
tutor profile.

Revision ID: 053_kc_session_overlay
Revises: 052_kc_goals_parent_courses
Create Date: 2026-12-04
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "053_kc_session_overlay"
down_revision: Union[str, None] = "052_kc_goals_parent_courses"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "kc_sessions",
        sa.Column("session_overlay", sa.JSON(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_column("kc_sessions", "session_overlay")
