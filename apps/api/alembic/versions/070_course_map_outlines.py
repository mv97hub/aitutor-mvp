"""Store accepted Natural Earth crop outlines and a pending crop on a course.

Revision ID: 070_course_map_outlines
Revises: 069_course_maps
Create Date: 2026-12-27
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "070_course_map_outlines"
down_revision: Union[str, Sequence[str], None] = "069_course_maps"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "kc_goals",
        sa.Column("map_outlines", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "kc_goals",
        sa.Column("pending_map_outline", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("kc_goals", "pending_map_outline")
    op.drop_column("kc_goals", "map_outlines")
