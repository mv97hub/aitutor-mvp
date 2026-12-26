"""Store authored schematic maps on a goals course.

Revision ID: 069_course_maps
Revises: 068_harness_luna_default
Create Date: 2026-12-26
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "069_course_maps"
down_revision: Union[str, Sequence[str], None] = "068_harness_luna_default"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "kc_goals",
        sa.Column("maps", sa.JSON(), nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    op.drop_column("kc_goals", "maps")
