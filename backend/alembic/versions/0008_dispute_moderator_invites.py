"""Add one-time invites for dispute moderators."""

from datetime import UTC, datetime

import sqlalchemy as sa

from alembic import op

revision = "0008_dispute_moderator_invites"
down_revision = "0007_order_disputes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    invites = op.create_table(
        "dispute_moderator_invites",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True)),
        sa.Column("claimed_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
    )
    # The release invite is stored only as a SHA-256 digest of a random 256-bit code.
    op.execute(
        sa.insert(invites).values(
            digest="144ffe9ece1d859a0fb47e9d35690157df4c1faf72268fcddebea63ff99b7c5a",
            expires_at=datetime(2026, 12, 5, 22, 54, 59, tzinfo=UTC),
        )
    )


def downgrade() -> None:
    op.drop_table("dispute_moderator_invites")
