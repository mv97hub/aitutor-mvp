"""Tester notes written during a lesson, kept apart from the transcript.

One row is one note. It points at the session and the last stored line.
Deleting the chat removes the note. Deleting that line keeps the note and
clears the message id.

Revision ID: 058_kc_tester_notes
Revises: 057_parent_habit_milestones
Create Date: 2026-12-12
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "058_kc_tester_notes"
down_revision: Union[str, Sequence[str], None] = "057_parent_habit_milestones"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "kc_tester_notes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("anchor_message_id", sa.Uuid(), nullable=True),
        sa.Column("anchor_seq", sa.Integer(), nullable=True),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("goal_id", sa.Uuid(), nullable=False),
        sa.Column("kc_id", sa.Uuid(), nullable=False),
        sa.Column("step_label", sa.Text(), nullable=False, server_default=""),
        sa.Column("active_block_type", sa.String(length=80), nullable=False, server_default=""),
        sa.Column("active_substep_label", sa.Text(), nullable=False, server_default=""),
        sa.Column("reply_in_flight", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("suggestion", sa.Text(), nullable=False, server_default=""),
        sa.Column("tutor_profile_id", sa.String(length=120), nullable=True),
        sa.Column("tutor_model", sa.String(length=120), nullable=False, server_default=""),
        sa.CheckConstraint(
            "char_length(note) >= 1 AND char_length(note) <= 2000",
            name="ck_kc_tester_notes_note",
        ),
        sa.CheckConstraint(
            "char_length(suggestion) <= 2000",
            name="ck_kc_tester_notes_suggestion",
        ),
        sa.ForeignKeyConstraint(["session_id"], ["kc_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["anchor_message_id"], ["kc_messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["goal_id"], ["kc_goals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["kc_id"], ["kc_nodes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tutor_profile_id"], ["tutor_profiles.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_kc_tester_notes_session_id", "kc_tester_notes", ["session_id"])
    op.create_index("ix_kc_tester_notes_student_id", "kc_tester_notes", ["student_id"])
    op.create_index("ix_kc_tester_notes_goal_id", "kc_tester_notes", ["goal_id"])
    op.create_index("ix_kc_tester_notes_created_at", "kc_tester_notes", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_kc_tester_notes_created_at", table_name="kc_tester_notes")
    op.drop_index("ix_kc_tester_notes_goal_id", table_name="kc_tester_notes")
    op.drop_index("ix_kc_tester_notes_student_id", table_name="kc_tester_notes")
    op.drop_index("ix_kc_tester_notes_session_id", table_name="kc_tester_notes")
    op.drop_table("kc_tester_notes")
