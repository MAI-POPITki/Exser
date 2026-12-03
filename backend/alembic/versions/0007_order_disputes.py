"""Add moderation cases with private evidence and work handoff."""

import sqlalchemy as sa

from alembic import op

revision = "0007_order_disputes"
down_revision = "0006_marketplace_tools"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("can_moderate_disputes", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column("orders", sa.Column("work_submitted_at", sa.DateTime(timezone=True)))
    op.create_table(
        "order_disputes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "order_id",
            sa.Integer(),
            sa.ForeignKey("orders.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("previous_order_status", sa.String(20), nullable=False),
        sa.Column("status", sa.String(16), server_default="OPEN", nullable=False),
        sa.Column("outcome", sa.String(20)),
        sa.Column("recommended_amount", sa.Integer()),
        sa.Column("decision_reason", sa.Text()),
        sa.Column("decided_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_order_disputes_status", "order_disputes", ["status"])
    op.create_table(
        "dispute_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "dispute_id",
            sa.Integer(),
            sa.ForeignKey("order_disputes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("author_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("author_kind", sa.String(12), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_dispute_entries_dispute_id", "dispute_entries", ["dispute_id"])
    op.create_table(
        "dispute_photos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "entry_id",
            sa.Integer(),
            sa.ForeignKey("dispute_entries.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("data", sa.LargeBinary(), nullable=False),
    )
    op.create_index("ix_dispute_photos_entry_id", "dispute_photos", ["entry_id"])


def downgrade() -> None:
    op.drop_table("dispute_photos")
    op.drop_table("dispute_entries")
    op.drop_table("order_disputes")
    op.drop_column("orders", "work_submitted_at")
    op.drop_column("users", "can_moderate_disputes")
