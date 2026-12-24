"""Allow the 18+ adult age band on courses and learning-goal courses.

Revision ID: 067_adult_18_plus_audience
Revises: 066_goals_only_courses
Create Date: 2026-12-24
"""

from typing import Sequence, Union

from alembic import op

revision: str = "067_adult_18_plus_audience"
down_revision: Union[str, Sequence[str], None] = "066_goals_only_courses"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("ck_kc_goals_audience", "kc_goals", type_="check")
    op.create_check_constraint(
        "ck_kc_goals_audience",
        "kc_goals",
        "audience IN ('6-8', '9-11', '12-14', '15-17', '18+')",
    )
    op.drop_constraint("ck_courses_audience", "courses", type_="check")
    op.create_check_constraint(
        "ck_courses_audience",
        "courses",
        "audience IN ('6-8', '9-11', '12-14', '15-17', '18+')",
    )


def downgrade() -> None:
    op.execute("UPDATE kc_goals SET audience = '15-17' WHERE audience = '18+'")
    op.drop_constraint("ck_kc_goals_audience", "kc_goals", type_="check")
    op.create_check_constraint(
        "ck_kc_goals_audience",
        "kc_goals",
        "audience IN ('6-8', '9-11', '12-14', '15-17')",
    )
    op.execute("UPDATE courses SET audience = '15-17' WHERE audience = '18+'")
    op.drop_constraint("ck_courses_audience", "courses", type_="check")
    op.create_check_constraint(
        "ck_courses_audience",
        "courses",
        "audience IN ('6-8', '9-11', '12-14', '15-17')",
    )
