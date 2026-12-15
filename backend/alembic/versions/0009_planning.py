"""planning

Revision ID: 0009
Revises: 0008_dispute_moderator_invites
Create Date: 2026-12-15 19:40:36.834527
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008_dispute_moderator_invites"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "refresh_sessions",
        sa.Column("digest", sa.String(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("digest"),
    )
    op.create_table(
        "company_staff",
        sa.Column("company_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("company_id", "user_id"),
    )
    op.create_table(
        "service_vectors",
        sa.Column("service_id", sa.Integer(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("embedding", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("service_id"),
    )
    op.add_column("availability_slots", sa.Column("company_id", sa.Integer(), nullable=True))
    op.add_column("availability_slots", sa.Column("service_id", sa.Integer(), nullable=True))
    op.add_column(
        "availability_slots",
        sa.Column("discount_pct", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "availability_slots", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_foreign_key(
        "fk_slot_company",
        "availability_slots",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_slot_service",
        "availability_slots",
        "services",
        ["service_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.add_column("orders", sa.Column("base_price", sa.Integer(), nullable=True))
    op.add_column("orders", sa.Column("discount_pct", sa.Integer(), nullable=True))
    op.add_column("orders", sa.Column("assigned_id", sa.Integer(), nullable=True))
    op.add_column("orders", sa.Column("visit_lat", sa.Float(), nullable=True))
    op.add_column("orders", sa.Column("visit_lon", sa.Float(), nullable=True))
    op.add_column("orders", sa.Column("batch_key", sa.String(), nullable=True))
    op.add_column("orders", sa.Column("plan_key", sa.String(), nullable=True))
    if (
        op.get_bind().scalar(
            sa.text(
                "SELECT task_id FROM orders WHERE task_id IS NOT NULL "
                "GROUP BY task_id HAVING count(*)>1 LIMIT 1"
            )
        )
        is not None
    ):
        raise RuntimeError("Найдены дубли заказов по заданиям. Проверьте их до миграции.")
    op.create_index("uq_one_order_per_task", "orders", ["task_id"], unique=True)
    op.create_foreign_key("fk_order_master", "orders", "users", ["assigned_id"], ["id"])


def downgrade() -> None:
    op.drop_constraint("fk_order_master", "orders", type_="foreignkey")
    op.drop_index("uq_one_order_per_task", table_name="orders")
    op.drop_column("orders", "plan_key")
    op.drop_column("orders", "batch_key")
    op.drop_column("orders", "visit_lon")
    op.drop_column("orders", "visit_lat")
    op.drop_column("orders", "assigned_id")
    op.drop_column("orders", "discount_pct")
    op.drop_column("orders", "base_price")
    op.drop_constraint("fk_slot_service", "availability_slots", type_="foreignkey")
    op.drop_constraint("fk_slot_company", "availability_slots", type_="foreignkey")
    op.drop_column("availability_slots", "expires_at")
    op.drop_column("availability_slots", "discount_pct")
    op.drop_column("availability_slots", "service_id")
    op.drop_column("availability_slots", "company_id")
    op.drop_table("service_vectors")
    op.drop_table("company_staff")
    op.drop_table("refresh_sessions")
