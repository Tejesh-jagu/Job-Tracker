"""Add follow_up_at column to job_applications.

Revision ID: 20261210_0003
Revises: 20261210_0002
Create Date: 2026-12-10 17:30:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261210_0003"
down_revision: Union[str, Sequence[str], None] = "20261210_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add nullable follow_up_at date column and index on job_applications."""
    op.add_column(
        "job_applications",
        sa.Column("follow_up_at", sa.Date(), nullable=True),
    )
    op.create_index(
        op.f("ix_job_applications_follow_up_at"),
        "job_applications",
        ["follow_up_at"],
        unique=False,
    )


def downgrade() -> None:
    """Remove follow_up_at index and column from job_applications."""
    op.drop_index(op.f("ix_job_applications_follow_up_at"), table_name="job_applications")
    op.drop_column("job_applications", "follow_up_at")

