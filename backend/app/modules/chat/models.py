from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin
from app.modules.users.models import User


class Chat(TimestampMixin, Base):
    __tablename__ = "chats"
    __table_args__ = (
        CheckConstraint("customer_id <> provider_id", name="ck_chats_distinct_participants"),
        # A deleted source becomes NULL; its conversation and title remain available.
        CheckConstraint(
            "num_nonnulls(service_id, order_id, application_id) <= 1",
            name="ck_chats_single_context",
        ),
        UniqueConstraint("service_id", "customer_id", name="uq_chats_service_customer"),
        UniqueConstraint("order_id", name="uq_chats_order"),
        UniqueConstraint("application_id", name="uq_chats_application"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    service_id: Mapped[int | None] = mapped_column(ForeignKey("services.id", ondelete="SET NULL"))
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    application_id: Mapped[int | None] = mapped_column(
        ForeignKey("applications.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(200))

    customer: Mapped[User] = relationship(foreign_keys=[customer_id])
    provider: Mapped[User] = relationship(foreign_keys=[provider_id])


class Message(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        Index("ix_chat_messages_chat_id_id", "chat_id", "id"),
        CheckConstraint("length(btrim(body)) BETWEEN 1 AND 4000", name="ck_chat_messages_body"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"))
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
