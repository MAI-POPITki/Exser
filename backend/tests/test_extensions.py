from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.ai.provider import MockAIProvider
from app.modules.categories.models import Category
from app.modules.logistics.grouper import GeoOrder, HaversineOrderGrouper, haversine_km
from app.modules.payments.provider import MockPaymentProvider, PaymentStatus


def test_mock_ai_provider_unit_and_endpoint(client: TestClient, db_session: Session) -> None:
    ai = MockAIProvider()

    plumbing = ai.generate_task_draft("Потек кран на кухне, срочно нужен сантехник")
    assert plumbing.category_slug == "plumbing"
    assert plumbing.estimated_budget == 2000
    assert len(plumbing.checklist) >= 3

    pets = ai.generate_task_draft("Нужно выгулять собаку сегодня в 18:00")
    assert pets.category_slug == "pet-walking"

    fallback = ai.generate_task_draft("Помочь переставить шкаф в комнате")
    assert fallback.category_slug == "errands"

    assert ai.moderate_text("Нужна уборка квартиры").is_safe is True
    unsafe = ai.moderate_text("Помогите провернуть мошенничество")
    assert unsafe.is_safe is False
    assert len(unsafe.flagged_reasons) == 1

    # API endpoint test
    cat = Category(slug="cleaning", name="Клининг")
    db_session.add(cat)
    db_session.commit()
    db_session.refresh(cat)

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "aiuser@exser.local",
            "password": "Password123!",
            "full_name": "AI User",
        },
    )
    token = reg.json()["access_token"]

    res = client.post(
        "/api/v1/ai/generate-task",
        headers={"Authorization": f"Bearer {token}"},
        json={"prompt": "Нужна генеральная уборка двухкомнатной квартиры"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["category_slug"] == "cleaning"
    assert data["category_id"] == cat.id
    assert data["provider"] == "mock"

    blocked = client.post(
        "/api/v1/ai/generate-task",
        headers={"Authorization": f"Bearer {token}"},
        json={"prompt": "Нужна подделка документов"},
    )
    assert blocked.status_code == 400
    assert blocked.json()["code"] == "MODERATION_REJECTED"


def test_mock_payment_provider() -> None:
    provider = MockPaymentProvider()

    # Create and confirm deal
    payment = provider.create_payment(order_id=101, amount=2500)
    assert payment.status == PaymentStatus.HELD
    assert provider.get_status(payment.payment_id).amount == 2500

    confirmed = provider.confirm_deal(payment.payment_id)
    assert confirmed.status == PaymentStatus.CONFIRMED

    # Cannot cancel already confirmed payment
    with pytest.raises(ValueError):
        provider.cancel_payment(payment.payment_id)

    # Can refund confirmed payment
    refunded = provider.refund_payment(payment.payment_id)
    assert refunded.status == PaymentStatus.REFUNDED

    # Cancel flow
    payment2 = provider.create_payment(order_id=102, amount=1000)
    cancelled = provider.cancel_payment(payment2.payment_id)
    assert cancelled.status == PaymentStatus.CANCELLED

    # Invalid amount
    with pytest.raises(ValueError):
        provider.create_payment(order_id=103, amount=0)


def test_haversine_order_grouper() -> None:
    assert haversine_km(55.7558, 37.6173, 55.7558, 37.6173) == pytest.approx(0.0, abs=1e-6)

    base_time = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    orders = [
        # Two nearby orders within 30 minutes -> should be grouped together
        GeoOrder(order_id=1, latitude=55.7558, longitude=37.6173, scheduled_at=base_time),
        GeoOrder(
            order_id=2,
            latitude=55.7600,
            longitude=37.6200,
            scheduled_at=base_time + timedelta(minutes=30),
        ),
        # Nearby order, but 4 hours later -> separate group
        GeoOrder(
            order_id=3,
            latitude=55.7560,
            longitude=37.6180,
            scheduled_at=base_time + timedelta(hours=4),
        ),
        # Far away order (> 10 km) at the same time -> separate group
        GeoOrder(
            order_id=4,
            latitude=55.8600,
            longitude=37.6173,
            scheduled_at=base_time + timedelta(minutes=15),
        ),
    ]

    grouper = HaversineOrderGrouper()
    groups = grouper.group_orders(orders, max_distance_km=3.0, max_time_diff_minutes=90)
    assert len(groups) == 3

    grouped_ids = [sorted(o.order_id for o in g.orders) for g in groups]
    assert [1, 2] in grouped_ids
    assert [3] in grouped_ids
    assert [4] in grouped_ids
