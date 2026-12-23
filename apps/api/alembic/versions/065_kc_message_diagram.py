"""Store a checked lesson diagram on a goals-lesson assistant message.

Revision ID: 065_kc_message_diagram
Revises: 064_depth_lines
Create Date: 2026-12-23
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "065_kc_message_diagram"
down_revision: Union[str, Sequence[str], None] = "064_depth_lines"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("kc_messages", sa.Column("diagram", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("kc_messages", "diagram")
