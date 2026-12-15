import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    select,
    text,
)
from sqlalchemy.orm import Mapped, column_property, mapped_column, relationship

from app.core.database import Base, TimestampMixin
from app.modules.disputes.models import OrderDispute

if TYPE_CHECKING:
    from app.modules.companies.models import Company
    from app.modules.services.models import Service
    from app.modules.tasks.models import Task
    from app.modules.users.models import User


class OrderStatus(str, enum.Enum):
    CREATED = "CREATED"
    CONFIRMED = "CONFIRMED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    DISPUTED = "DISPUTED"


class Order(TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "(provider_user_id IS NOT NULL AND company_id IS NULL) OR "
            "(provider_user_id IS NULL AND company_id IS NOT NULL)",
            name="ck_orders_provider_xor",
        ),
        Index("uq_one_order_per_task", "task_id", unique=True),
        CheckConstraint("price >= 0", name="ck_orders_price_non_negative"),
        Index(
            "uq_orders_active_slot",
            "availability_slot_id",
            unique=True,
            postgresql_where=text("availability_slot_id IS NOT NULL AND status <> 'CANCELLED'"),
        ),
    )

    base_price: Mapped[int | None]
    discount_pct: Mapped[int | None]
    assigned_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    visit_lat: Mapped[float | None]
    visit_lon: Mapped[float | None]
    batch_key: Mapped[str | None]
    plan_key: Mapped[str | None]
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    company_id: Mapped[int | None] = mapped_column(
        ForeignKey("companies.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    service_id: Mapped[int | None] = mapped_column(
        ForeignKey("services.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    task_id: Mapped[int | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    availability_slot_id: Mapped[int | None] = mapped_column(
        ForeignKey("availability_slots.id", ondelete="SET NULL", name="fk_orders_availability_slot")
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus, name="order_status"),
        default=OrderStatus.CREATED,
        server_default=OrderStatus.CREATED.value,
        index=True,
        nullable=False,
    )

    work_submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dispute_id: Mapped[int | None] = column_property(
        select(OrderDispute.id)
        .where(OrderDispute.order_id == id)
        .correlate_except(OrderDispute)
        .scalar_subquery()
    )

    customer: Mapped["User"] = relationship("User", foreign_keys=[customer_id])
    provider_user: Mapped["User | None"] = relationship("User", foreign_keys=[provider_user_id])
    company: Mapped["Company | None"] = relationship("Company")
    service: Mapped["Service | None"] = relationship("Service")
    task: Mapped["Task | None"] = relationship("Task")
