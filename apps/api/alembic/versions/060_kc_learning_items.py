"""Learning-goal lesson format: course and lesson fields, session state, and evidence.

Revision ID: 060_kc_learning_items
Revises: 059_two_way_speech_cache
Create Date: 2026-12-20
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "060_kc_learning_items"  # 21 chars <= 32
down_revision: Union[str, Sequence[str], None] = "059_two_way_speech_cache"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "kc_goals",
        sa.Column("lesson_format", sa.String(length=16), nullable=False, server_default="blocks"),
    )
    op.add_column(
        "kc_goals",
        sa.Column("steering_mode", sa.String(length=24), nullable=False, server_default="tutor_proposes"),
    )
    op.add_column(
        "kc_goals",
        sa.Column("outcomes", sa.JSON(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "kc_goals",
        sa.Column("done_rule", sa.JSON(), nullable=False, server_default="{}"),
    )
    op.create_check_constraint(
        "ck_kc_goals_lesson_format",
        "kc_goals",
        "lesson_format IN ('blocks', 'items')",
    )
    op.create_check_constraint(
        "ck_kc_goals_steering_mode",
        "kc_goals",
        "steering_mode IN ('free_chat_scored', 'tutor_proposes')",
    )

    op.add_column(
        "kc_nodes",
        sa.Column("learning_spec", sa.JSON(), nullable=False, server_default="{}"),
    )

    op.add_column(
        "kc_sessions",
        sa.Column("steering_mode", sa.String(length=24), nullable=True),
    )
    op.add_column(
        "kc_sessions",
        sa.Column("item_state", sa.JSON(), nullable=False, server_default="{}"),
    )
    op.add_column(
        "kc_sessions",
        sa.Column("learner_model", sa.JSON(), nullable=False, server_default="{}"),
    )

    op.create_table(
        "kc_evidence",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "session_id",
            sa.Uuid(),
            sa.ForeignKey("kc_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            sa.Uuid(),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "kc_id",
            sa.Uuid(),
            sa.ForeignKey("kc_nodes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("item_id", sa.String(length=32), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("correct", sa.Boolean(), nullable=True),
        sa.Column("with_help", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("decided_by", sa.String(length=16), nullable=False),
        sa.Column("message_seq", sa.Integer(), nullable=False),
        sa.Column("check_id", sa.String(length=32), nullable=True),
        sa.Column("quote", sa.Text(), nullable=False, server_default=""),
        sa.Column("reason", sa.String(length=48), nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("kind IN ('check', 'own_words')", name="ck_kc_evidence_kind"),
        sa.CheckConstraint(
            "status IN ('pending', 'counted', 'rejected', 'void')",
            name="ck_kc_evidence_status",
        ),
        sa.CheckConstraint(
            "decided_by IN ('code', 'scorer', 'tutor')",
            name="ck_kc_evidence_decided_by",
        ),
        sa.UniqueConstraint(
            "session_id",
            "item_id",
            "kind",
            "message_seq",
            name="uq_kc_evidence_once",
        ),
    )
    op.create_index("ix_kc_evidence_session_id", "kc_evidence", ["session_id"])
    op.create_index("ix_kc_evidence_student_id", "kc_evidence", ["student_id"])

    op.drop_constraint("ck_tutor_token_usage_session_for_chat", "tutor_token_usage", type_="check")
    op.drop_constraint("ck_tutor_token_usage_kind", "tutor_token_usage", type_="check")
    op.create_check_constraint(
        "ck_tutor_token_usage_kind",
        "tutor_token_usage",
        "kind IN ('speak', 'answer', 'judge', 'score', 'tts', 'asr')",
    )
    op.create_check_constraint(
        "ck_tutor_token_usage_session_for_chat",
        "tutor_token_usage",
        "(kind IN ('speak', 'answer', 'judge', 'score') AND session_id IS NOT NULL) OR kind IN ('tts', 'asr')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_tutor_token_usage_session_for_chat", "tutor_token_usage", type_="check")
    op.drop_constraint("ck_tutor_token_usage_kind", "tutor_token_usage", type_="check")
    op.execute("DELETE FROM tutor_token_usage WHERE kind = 'score'")
    op.create_check_constraint(
        "ck_tutor_token_usage_kind",
        "tutor_token_usage",
        "kind IN ('speak', 'answer', 'judge', 'tts', 'asr')",
    )
    op.create_check_constraint(
        "ck_tutor_token_usage_session_for_chat",
        "tutor_token_usage",
        "(kind IN ('speak', 'answer', 'judge') AND session_id IS NOT NULL) OR kind IN ('tts', 'asr')",
    )

    op.drop_index("ix_kc_evidence_student_id", table_name="kc_evidence")
    op.drop_index("ix_kc_evidence_session_id", table_name="kc_evidence")
    op.drop_table("kc_evidence")

    op.drop_column("kc_sessions", "learner_model")
    op.drop_column("kc_sessions", "item_state")
    op.drop_column("kc_sessions", "steering_mode")
    op.drop_column("kc_nodes", "learning_spec")

    op.drop_constraint("ck_kc_goals_steering_mode", "kc_goals", type_="check")
    op.drop_constraint("ck_kc_goals_lesson_format", "kc_goals", type_="check")
    op.drop_column("kc_goals", "done_rule")
    op.drop_column("kc_goals", "outcomes")
    op.drop_column("kc_goals", "steering_mode")
    op.drop_column("kc_goals", "lesson_format")
