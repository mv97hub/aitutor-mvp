"""Move the CreateCourse model default to GPT-6 Luna.

A saved CreateCourse model that is still the previous default, gpt-4o-mini,
becomes gpt-6-luna. Any other saved model stays as it is.

Revision ID: 062_studio_luna_default
Revises: 061_learner_memory
Create Date: 2026-12-20
"""

from typing import Sequence, Union

from alembic import op

revision: str = "062_studio_luna_default"
down_revision: Union[str, Sequence[str], None] = "061_learner_memory"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("studio_settings", "model", server_default="gpt-6-luna")
    op.execute("UPDATE studio_settings SET model = 'gpt-6-luna' WHERE model = 'gpt-4o-mini'")


def downgrade() -> None:
    op.execute("UPDATE studio_settings SET model = 'gpt-4o-mini' WHERE model = 'gpt-6-luna'")
    op.alter_column("studio_settings", "model", server_default="gpt-4o-mini")
