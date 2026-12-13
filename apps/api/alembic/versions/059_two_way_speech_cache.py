"""Two-way Qwen Audio 3.1 TTS cache and non-session speech token usage support.

Revision ID: 059_two_way_speech_cache
Revises: 058_kc_tester_notes
Create Date: 2026-12-13
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "059_two_way_speech_cache"  # 24 chars <= 32
down_revision: Union[str, Sequence[str], None] = "058_kc_tester_notes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tts_audio_cache",
        sa.Column("cache_key", sa.String(length=64), primary_key=True),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("voice_preset", sa.String(length=40), nullable=False),
        sa.Column("speed", sa.String(length=8), nullable=False),
        sa.Column("mime_type", sa.String(length=32), nullable=False, server_default="audio/mpeg"),
        sa.Column("byte_length", sa.Integer(), nullable=False),
        sa.Column("audio_bytes", sa.LargeBinary(), nullable=False),
        sa.Column("hit_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "last_accessed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "byte_length > 0 AND byte_length <= 524288",
            name="ck_tts_audio_cache_byte_length",
        ),
    )
    op.create_index("ix_tts_audio_cache_last_accessed", "tts_audio_cache", ["last_accessed_at"])

    op.alter_column("tutor_token_usage", "session_id", existing_type=sa.Uuid(), nullable=True)
    op.drop_constraint("ck_tutor_token_usage_kind", "tutor_token_usage", type_="check")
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


def downgrade() -> None:
    op.drop_constraint("ck_tutor_token_usage_session_for_chat", "tutor_token_usage", type_="check")
    op.drop_constraint("ck_tutor_token_usage_kind", "tutor_token_usage", type_="check")
    op.execute("DELETE FROM tutor_token_usage WHERE kind IN ('tts', 'asr') OR session_id IS NULL")
    op.create_check_constraint(
        "ck_tutor_token_usage_kind",
        "tutor_token_usage",
        "kind IN ('speak', 'answer', 'judge')",
    )
    op.alter_column("tutor_token_usage", "session_id", existing_type=sa.Uuid(), nullable=False)
    op.drop_index("ix_tts_audio_cache_last_accessed", table_name="tts_audio_cache")
    op.drop_table("tts_audio_cache")
