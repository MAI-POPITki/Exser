import enum
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime


class PaymentStatus(str, enum.Enum):
    PENDING = "PENDING"
    HELD = "HELD"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
    REFUNDED = "REFUNDED"


@dataclass
class PaymentRecord:
    payment_id: str
    order_id: int
    amount: int
    currency: str = "RUB"
    status: PaymentStatus = PaymentStatus.HELD
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class PaymentProvider(ABC):
    """Abstract payment/escrow interface (P2 YooKassa safe-deal ready)."""

    @abstractmethod
    def create_payment(self, order_id: int, amount: int, currency: str = "RUB") -> PaymentRecord:
        raise NotImplementedError

    @abstractmethod
    def get_status(self, payment_id: str) -> PaymentRecord:
        raise NotImplementedError

    @abstractmethod
    def cancel_payment(self, payment_id: str) -> PaymentRecord:
        raise NotImplementedError

    @abstractmethod
    def refund_payment(self, payment_id: str) -> PaymentRecord:
        raise NotImplementedError

    @abstractmethod
    def confirm_deal(self, payment_id: str) -> PaymentRecord:
        raise NotImplementedError


class MockPaymentProvider(PaymentProvider):
    """In-memory mock payment provider without storing any card or bank data."""

    def __init__(self) -> None:
        self._records: dict[str, PaymentRecord] = {}

    def _get(self, payment_id: str) -> PaymentRecord:
        record = self._records.get(payment_id)
        if record is None:
            raise KeyError(f"Payment not found: {payment_id}")
        return record

    def create_payment(self, order_id: int, amount: int, currency: str = "RUB") -> PaymentRecord:
        if amount <= 0:
            raise ValueError("Payment amount must be positive")
        payment_id = f"mock_pay_{uuid.uuid4().hex[:12]}"
        record = PaymentRecord(
            payment_id=payment_id,
            order_id=order_id,
            amount=amount,
            currency=currency,
            status=PaymentStatus.HELD,
        )
        self._records[payment_id] = record
        return record

    def get_status(self, payment_id: str) -> PaymentRecord:
        return self._get(payment_id)

    def cancel_payment(self, payment_id: str) -> PaymentRecord:
        record = self._get(payment_id)
        if record.status not in (PaymentStatus.PENDING, PaymentStatus.HELD):
            raise ValueError(f"Cannot cancel payment in status {record.status.value}")
        record.status = PaymentStatus.CANCELLED
        return record

    def refund_payment(self, payment_id: str) -> PaymentRecord:
        record = self._get(payment_id)
        if record.status not in (PaymentStatus.HELD, PaymentStatus.CONFIRMED):
            raise ValueError(f"Cannot refund payment in status {record.status.value}")
        record.status = PaymentStatus.REFUNDED
        return record

    def confirm_deal(self, payment_id: str) -> PaymentRecord:
        record = self._get(payment_id)
        if record.status != PaymentStatus.HELD:
            raise ValueError(f"Cannot confirm payment in status {record.status.value}")
        record.status = PaymentStatus.CONFIRMED
        return record
