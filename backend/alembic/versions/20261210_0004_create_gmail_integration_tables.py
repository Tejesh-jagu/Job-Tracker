"""Create gmail_connections, gmail_oauth_states, and gmail_synced_emails tables.

Revision ID: 20261210_0004
Revises: 20261210_0003
Create Date: 2026-12-10 17:35:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261210_0004"
down_revision: Union[str, Sequence[str], None] = "20261210_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create Gmail OAuth and synced email tables."""
    op.create_table(
        "gmail_connections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("gmail_email", sa.String(length=320), nullable=True),
        sa.Column("encrypted_refresh_token", sa.Text(), nullable=False),
        sa.Column("scopes", sa.String(length=512), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("last_history_id", sa.String(length=64), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_error", sa.String(length=500), nullable=True),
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
            ["user_id"],
            ["users.id"],
            name=op.f("fk_gmail_connections_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gmail_connections")),
        sa.UniqueConstraint("user_id", name="uq_gmail_connections_user_id"),
    )
    op.create_index(op.f("ix_gmail_connections_next_sync_at"), "gmail_connections", ["next_sync_at"], unique=False)
    op.create_index(op.f("ix_gmail_connections_status"), "gmail_connections", ["status"], unique=False)
    op.create_index(op.f("ix_gmail_connections_user_id"), "gmail_connections", ["user_id"], unique=False)

    op.create_table(
        "gmail_oauth_states",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("state_hash", sa.String(length=64), nullable=False),
        sa.Column("code_verifier", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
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
            ["session_id"],
            ["user_sessions.id"],
            name=op.f("fk_gmail_oauth_states_session_id_user_sessions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_gmail_oauth_states_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gmail_oauth_states")),
    )
    op.create_index(op.f("ix_gmail_oauth_states_expires_at"), "gmail_oauth_states", ["expires_at"], unique=False)
    op.create_index(op.f("ix_gmail_oauth_states_session_id"), "gmail_oauth_states", ["session_id"], unique=False)
    op.create_index(op.f("ix_gmail_oauth_states_state_hash"), "gmail_oauth_states", ["state_hash"], unique=True)
    op.create_index(op.f("ix_gmail_oauth_states_user_id"), "gmail_oauth_states", ["user_id"], unique=False)

    op.create_table(
        "gmail_synced_emails",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("gmail_message_id", sa.String(length=128), nullable=False),
        sa.Column("gmail_thread_id", sa.String(length=128), nullable=True),
        sa.Column("sender", sa.String(length=320), nullable=False),
        sa.Column("subject", sa.String(length=500), nullable=False),
        sa.Column("snippet", sa.String(length=1000), nullable=True),
        sa.Column("body_preview", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_recruitment_email", sa.Boolean(), nullable=False),
        sa.Column("classification", sa.String(length=40), nullable=True),
        sa.Column("suggested_status", sa.String(length=32), nullable=True),
        sa.Column("matched_company_id", sa.Uuid(), nullable=True),
        sa.Column("matched_company_name", sa.String(length=160), nullable=True),
        sa.Column("matched_application_id", sa.Uuid(), nullable=True),
        sa.Column("match_confidence", sa.String(length=24), nullable=True),
        sa.Column("match_reason", sa.String(length=300), nullable=True),
        sa.Column("review_status", sa.String(length=24), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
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
            ["connection_id"],
            ["gmail_connections.id"],
            name=op.f("fk_gmail_synced_emails_connection_id_gmail_connections"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["matched_application_id"],
            ["job_applications.id"],
            name=op.f("fk_gmail_synced_emails_matched_application_id_job_applications"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["matched_company_id"],
            ["companies.id"],
            name=op.f("fk_gmail_synced_emails_matched_company_id_companies"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_gmail_synced_emails_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gmail_synced_emails")),
        sa.UniqueConstraint(
            "user_id",
            "gmail_message_id",
            name="uq_gmail_synced_emails_user_message",
        ),
    )
    op.create_index(op.f("ix_gmail_synced_emails_connection_id"), "gmail_synced_emails", ["connection_id"], unique=False)
    op.create_index(op.f("ix_gmail_synced_emails_is_recruitment_email"), "gmail_synced_emails", ["is_recruitment_email"], unique=False)
    op.create_index(op.f("ix_gmail_synced_emails_received_at"), "gmail_synced_emails", ["received_at"], unique=False)
    op.create_index(op.f("ix_gmail_synced_emails_review_status"), "gmail_synced_emails", ["review_status"], unique=False)
    op.create_index(op.f("ix_gmail_synced_emails_user_id"), "gmail_synced_emails", ["user_id"], unique=False)


def downgrade() -> None:
    """Drop Gmail integration tables."""
    op.drop_index(op.f("ix_gmail_synced_emails_user_id"), table_name="gmail_synced_emails")
    op.drop_index(op.f("ix_gmail_synced_emails_review_status"), table_name="gmail_synced_emails")
    op.drop_index(op.f("ix_gmail_synced_emails_received_at"), table_name="gmail_synced_emails")
    op.drop_index(op.f("ix_gmail_synced_emails_is_recruitment_email"), table_name="gmail_synced_emails")
    op.drop_index(op.f("ix_gmail_synced_emails_connection_id"), table_name="gmail_synced_emails")
    op.drop_table("gmail_synced_emails")
    op.drop_index(op.f("ix_gmail_oauth_states_user_id"), table_name="gmail_oauth_states")
    op.drop_index(op.f("ix_gmail_oauth_states_state_hash"), table_name="gmail_oauth_states")
    op.drop_index(op.f("ix_gmail_oauth_states_session_id"), table_name="gmail_oauth_states")
    op.drop_index(op.f("ix_gmail_oauth_states_expires_at"), table_name="gmail_oauth_states")
    op.drop_table("gmail_oauth_states")
    op.drop_index(op.f("ix_gmail_connections_user_id"), table_name="gmail_connections")
    op.drop_index(op.f("ix_gmail_connections_status"), table_name="gmail_connections")
    op.drop_index(op.f("ix_gmail_connections_next_sync_at"), table_name="gmail_connections")
    op.drop_table("gmail_connections")

