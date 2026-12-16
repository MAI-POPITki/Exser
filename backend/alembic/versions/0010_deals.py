"""Neighbourhood bookings, bundles and negotiated visits."""

import sqlalchemy as sa

from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade():
    def user():
        return sa.ForeignKey("users.id", ondelete="CASCADE")

    op.create_table(
        "deals",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("owner_id", sa.Integer, user(), nullable=False),
        sa.Column("title", sa.String, nullable=False),
        sa.Column("items", sa.JSON, nullable=False),
        sa.Column("minimum", sa.Integer, nullable=False),
        sa.Column("discount", sa.Integer, nullable=False),
        sa.Column("closed", sa.Boolean, nullable=False),
    )
    op.create_table(
        "deal_enrollments",
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.Column("deal_id", sa.Integer, sa.ForeignKey("deals.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("user_id", sa.Integer, user(), primary_key=True),
    )
    op.create_table(
        "move_offers",
        sa.Column("order_id", sa.Integer, sa.ForeignKey("orders.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("neighbor_id", sa.Integer, sa.ForeignKey("orders.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("author_id", sa.Integer, user(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("original", sa.DateTime(timezone=True), nullable=False),
        sa.Column("price", sa.Integer, nullable=False),
        sa.Column("discount", sa.Integer, nullable=False),
        sa.Column("token", sa.String, nullable=False),
    )


def downgrade():
    op.drop_table("move_offers")
    op.drop_table("deal_enrollments")
    op.drop_table("deals")
