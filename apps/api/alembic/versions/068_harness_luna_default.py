"""Move starter test children from gpt-4.1 to GPT-6 Luna.

A stored starter child whose tutor model is still the previous default, gpt-4.1,
becomes gpt-6-luna. Any other saved tutor model stays as it is. Custom test
children outside the starter numbers are left alone.

Revision ID: 068_harness_luna_default
Revises: 067_adult_18_plus_audience
Create Date: 2026-12-26
"""

from typing import Sequence, Union

from alembic import op

revision: str = "068_harness_luna_default"
down_revision: Union[str, Sequence[str], None] = "067_adult_18_plus_audience"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE harness_personas
        SET child_profile = jsonb_set(
            COALESCE(child_profile::jsonb, '{}'::jsonb),
            '{tutor_model}',
            '"gpt-6-luna"'
        )::json
        WHERE number BETWEEN 1 AND 14
          AND child_profile->>'tutor_model' = 'gpt-4.1'
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE harness_personas
        SET child_profile = jsonb_set(
            COALESCE(child_profile::jsonb, '{}'::jsonb),
            '{tutor_model}',
            '"gpt-4.1"'
        )::json
        WHERE number BETWEEN 1 AND 14
          AND child_profile->>'tutor_model' = 'gpt-6-luna'
        """
    )
