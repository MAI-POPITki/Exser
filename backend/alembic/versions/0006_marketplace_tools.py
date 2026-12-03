"""Add favorites and bookable availability."""

import sqlalchemy as sa

from alembic import op

revision = "0006_marketplace_tools"
down_revision = "0005_chat_read_photos"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "availability_slots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "provider_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("starts_at < ends_at", name="ck_availability_slot_range"),
    )
    op.create_index("ix_availability_slots_provider_id", "availability_slots", ["provider_id"])
    op.add_column("orders", sa.Column("availability_slot_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_orders_availability_slot",
        "orders",
        "availability_slots",
        ["availability_slot_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "uq_orders_active_slot",
        "orders",
        ["availability_slot_id"],
        unique=True,
        postgresql_where=sa.text("availability_slot_id IS NOT NULL AND status <> 'CANCELLED'"),
    )
    op.create_table(
        "favorites",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("service_id", sa.Integer(), sa.ForeignKey("services.id", ondelete="CASCADE")),
        sa.Column("provider_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE")),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="CASCADE")),
        sa.CheckConstraint(
            "num_nonnulls(service_id, provider_id, company_id) = 1",
            name="ck_favorites_single_target",
        ),
        sa.UniqueConstraint("user_id", "service_id", name="uq_favorites_service"),
        sa.UniqueConstraint("user_id", "provider_id", name="uq_favorites_provider"),
        sa.UniqueConstraint("user_id", "company_id", name="uq_favorites_company"),
    )


def downgrade() -> None:
    op.drop_table("favorites")
    op.drop_index("uq_orders_active_slot", table_name="orders")
    op.drop_constraint("fk_orders_availability_slot", "orders", type_="foreignkey")
    op.drop_column("orders", "availability_slot_id")
    op.drop_table("availability_slots")
