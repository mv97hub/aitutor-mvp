"""Store optional video links on each knowledge component.

Revision ID: 075_component_video_links
Revises: 074_current_tutor_settings
Create Date: 2026-12-31
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "075_component_video_links"
down_revision: Union[str, Sequence[str], None] = "074_current_tutor_settings"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "kc_nodes",
        sa.Column("video_links", sa.JSON(), nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    op.drop_column("kc_nodes", "video_links")
