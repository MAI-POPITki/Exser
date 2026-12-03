"""Add read state and photos for chat and tasks."""

import sqlalchemy as sa

from alembic import op

revision = "0005_chat_read_photos"
down_revision = "0004_chat"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for column in ("customer_last_read_id", "provider_last_read_id"):
        op.add_column("chats", sa.Column(column, sa.Integer(), server_default="0", nullable=False))
    op.execute(
        """
        UPDATE chats SET customer_last_read_id = latest.id, provider_last_read_id = latest.id
        FROM (SELECT chat_id, max(id) AS id FROM chat_messages GROUP BY chat_id) AS latest
        WHERE chats.id = latest.chat_id
        """
    )
    op.add_column("chat_messages", sa.Column("photo", sa.LargeBinary()))
    op.drop_constraint("ck_chat_messages_body", "chat_messages", type_="check")
    op.create_check_constraint(
        "ck_chat_messages_body_or_photo",
        "chat_messages",
        "length(btrim(body)) <= 4000 AND (length(btrim(body)) > 0 OR photo IS NOT NULL)",
    )
    op.create_table(
        "task_photos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "task_id", sa.Integer(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("data", sa.LargeBinary(), nullable=False),
    )
    op.create_index("ix_task_photos_task_id", "task_photos", ["task_id"])


def downgrade() -> None:
    op.drop_table("task_photos")
    op.drop_constraint("ck_chat_messages_body_or_photo", "chat_messages", type_="check")
    op.execute("UPDATE chat_messages SET body = 'Фото' WHERE length(btrim(body)) = 0")
    op.create_check_constraint(
        "ck_chat_messages_body", "chat_messages", "length(btrim(body)) BETWEEN 1 AND 4000"
    )
    op.drop_column("chat_messages", "photo")
    for column in ("customer_last_read_id", "provider_last_read_id"):
        op.drop_column("chats", column)
