"""Create application_reminders and application_interviews tables.

Revision ID: 20261210_0005
Revises: 20261210_0004
Create Date: 2026-12-10 17:40:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261210_0005"
down_revision: Union[str, Sequence[str], None] = "20261210_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create application_interviews and application_reminders tables."""
    op.create_table(
        "application_interviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=False),
        sa.Column("round_name", sa.String(length=120), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("location_or_url", sa.String(length=500), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["job_applications.id"],
            name=op.f("fk_application_interviews_application_id_job_applications"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_application_interviews_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_application_interviews")),
    )
    op.create_index(op.f("ix_application_interviews_application_id"), "application_interviews", ["application_id"], unique=False)
    op.create_index(op.f("ix_application_interviews_scheduled_at"), "application_interviews", ["scheduled_at"], unique=False)
    op.create_index(op.f("ix_application_interviews_status"), "application_interviews", ["status"], unique=False)
    op.create_index(op.f("ix_application_interviews_user_id"), "application_interviews", ["user_id"], unique=False)

    op.create_table(
        "application_reminders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("reminder_type", sa.String(length=32), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["job_applications.id"],
            name=op.f("fk_application_reminders_application_id_job_applications"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_application_reminders_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_application_reminders")),
    )
    op.create_index(op.f("ix_application_reminders_application_id"), "application_reminders", ["application_id"], unique=False)
    op.create_index(op.f("ix_application_reminders_due_at"), "application_reminders", ["due_at"], unique=False)
    op.create_index(op.f("ix_application_reminders_status"), "application_reminders", ["status"], unique=False)
    op.create_index(op.f("ix_application_reminders_user_id"), "application_reminders", ["user_id"], unique=False)


def downgrade() -> None:
    """Drop application_reminders and application_interviews tables."""
    op.drop_index(op.f("ix_application_reminders_user_id"), table_name="application_reminders")
    op.drop_index(op.f("ix_application_reminders_status"), table_name="application_reminders")
    op.drop_index(op.f("ix_application_reminders_due_at"), table_name="application_reminders")
    op.drop_index(op.f("ix_application_reminders_application_id"), table_name="application_reminders")
    op.drop_table("application_reminders")
    op.drop_index(op.f("ix_application_interviews_user_id"), table_name="application_interviews")
    op.drop_index(op.f("ix_application_interviews_status"), table_name="application_interviews")
    op.drop_index(op.f("ix_application_interviews_scheduled_at"), table_name="application_interviews")
    op.drop_index(op.f("ix_application_interviews_application_id"), table_name="application_interviews")
    op.drop_table("application_interviews")

