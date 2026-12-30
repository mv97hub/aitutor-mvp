"""Store current tutor voice settings and drop the old profile names.

Revision ID: 074_current_tutor_settings
Revises: 073_goals_only_runtime
Create Date: 2026-12-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "074_current_tutor_settings"
down_revision: Union[str, Sequence[str], None] = "073_goals_only_runtime"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tutor_profiles",
        sa.Column("vocabulary_register", sa.String(length=40), nullable=False, server_default="adaptive_to_child"),
    )
    op.add_column(
        "tutor_profiles",
        sa.Column("interest_weaving", sa.String(length=40), nullable=False, server_default="subtle_natural"),
    )
    op.execute(
        """
        UPDATE tutor_profiles
        SET vocabulary_register = COALESCE(NULLIF(kc_tutor_config->'voice'->>'vocabulary_register', ''), 'adaptive_to_child'),
            interest_weaving = COALESCE(NULLIF(kc_tutor_config->'voice'->>'interest_weaving', ''), 'subtle_natural')
        """
    )
    op.drop_column("tutor_profiles", "lexicon")
    op.drop_column("tutor_profiles", "use_interests")


def downgrade() -> None:
    op.add_column(
        "tutor_profiles",
        sa.Column("lexicon", sa.String(length=40), nullable=False, server_default="adaptive_to_child"),
    )
    op.add_column(
        "tutor_profiles",
        sa.Column("use_interests", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.execute(
        """
        UPDATE tutor_profiles
        SET lexicon = vocabulary_register,
            use_interests = interest_weaving <> 'off'
        """
    )
    op.drop_column("tutor_profiles", "vocabulary_register")
    op.drop_column("tutor_profiles", "interest_weaving")
