from datetime import UTC, datetime, timedelta

import pytest

from app.modules.marketplace.deals import rate, reduced
from app.modules.marketplace.models import Deal
from app.modules.orders.models import Order
from tests.test_marketplace_features import publish_service

root = "/api/v1/deals"


def test_discount_steps():
    deal = Deal(kind="group", minimum=3, discount=10)
    assert rate(deal, 3) == 10
    assert rate(deal, 4) == 15
    assert reduced(1000, rate(deal, 20)) == 100


@pytest.mark.parametrize("kind", ["group", "queue"])
def test_departure(client, marketplace, db_session, kind):
    cat, [(_, owner), (_, first), (_, second)] = marketplace
    svc = publish_service(client, cat, owner)
    payload = dict(kind=kind, title="Сокол", ids=[svc], minimum=2, discount=10)
    assert client.post(root, headers=first, json=payload).status_code == 403
    key = client.post(root, headers=owner, json=payload).json()["id"]
    url = f"{root}/{key}"
    start = datetime.now(UTC) + timedelta(days=2)
    schedule = dict(starts_at=start.isoformat(), count=2)
    for _ in range(2):
        assert client.put(url + "/join", headers=second).is_success
    assert client.post(url + "/book", headers=owner, json=schedule).status_code == 409
    assert client.put(url + "/join", headers=first).is_success
    assert client.post(url + "/book", headers=first, json=schedule).status_code == 403
    result = client.post(url + "/book", headers=owner, json=schedule).json()
    a, b = [db_session.get(Order, key) for key in result["orders"]]
    assert a.price == b.price == 900
    assert a.scheduled_at == start
    assert b.scheduled_at == start + timedelta(minutes=75)
    assert client.post(url + "/book", headers=owner, json=schedule).status_code == 409


def test_company_combo(client, marketplace, db_session):
    cat, [(_, owner), (_, customer), _] = marketplace
    company = client.post("/api/v1/companies", headers=owner, json={"name": "Сервис"}).json()["id"]
    ids = [publish_service(client, cat, owner, title, company_id=company)
           for title in ("Уборка кухни", "Мойка окон")]
    payload = dict(kind="combo", title="Дом", ids=ids, minimum=2, discount=20)
    key = client.post(root, headers=owner, json=payload).json()["id"]
    start = datetime.now(UTC) + timedelta(days=3)
    schedule = dict(starts_at=start.isoformat(), count=0)
    url = f"{root}/{key}/book"
    orders = client.post(url, headers=customer, json=schedule).json()["orders"]
    assert len(orders) == 2
    assert sum(db_session.get(Order, i).price for i in orders) == 1600
    assert set(client.post(url, headers=customer, json=schedule).json()["orders"]) == set(orders)


def test_move_requires_consent(client, marketplace, db_session):
    cat, [(_, owner), (_, first), (_, second)] = marketplace
    svc = publish_service(client, cat, owner)
    start = datetime.now(UTC) + timedelta(days=3)
    ids = []
    for who in (first, second):
        payload = dict(service_id=svc, scheduled_at=start.isoformat())
        key = client.post("/api/v1/orders", headers=who, json=payload).json()["id"]
        ids.append(key)
        point = dict(lat=55.7, lon=37.6)
        assert client.put(f"/api/v1/together/{key}", headers=who, json=point).is_success
    assert client.get(root, headers=owner).json()["pairs"]
    later = start + timedelta(minutes=90)
    move = dict(neighbor=ids[0], starts_at=later.isoformat(), discount=15)
    assert client.put(f"{root}/move/{ids[1]}", headers=owner, json=move).is_success
    offer = client.get(root, headers=second).json()["offers"][0]
    assert db_session.get(Order, ids[1]).price == 1000
    answer = dict(token=offer["token"], accept=True)
    url = f"{root}/answer/{ids[1]}"
    assert client.put(url, headers=first, json=answer).status_code == 403
    assert client.put(url, headers=second, json=answer).is_success
    order = db_session.get(Order, ids[1])
    assert order.price == 850 and order.scheduled_at == later
    assert client.put(url, headers=second, json=answer).status_code == 409


def test_group_conflict_on_second_visit_leaves_no_partial_orders(client, marketplace, db_session):
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    cat, [(_, owner), (_, first), (_, second)] = marketplace
    svc = publish_service(client, cat, owner)
    payload = dict(kind="group", title="Сокол", ids=[svc], minimum=2, discount=10)
    key = client.post(root, headers=owner, json=payload).json()["id"]
    url = f"{root}/{key}"
    for who in (first, second):
        assert client.put(url + "/join", headers=who).is_success
    start = datetime.now(UTC) + timedelta(days=3)
    busy = dict(service_id=svc, scheduled_at=(start + timedelta(minutes=75)).isoformat())
    existing = client.post("/api/v1/orders", headers=first, json=busy).json()["id"]
    schedule = dict(starts_at=start.isoformat(), count=2)
    assert client.post(url + "/book", headers=owner, json=schedule).status_code == 409
    with Session(db_session.get_bind()) as reader:
        assert reader.scalars(select(Order.id)).all() == [existing]
        assert not reader.get(Deal, key).closed
    # The test client shares a session across requests. End the failed request here.
    db_session.rollback()
    schedule["starts_at"] = (start + timedelta(days=1)).isoformat()
    result = client.post(url + "/book", headers=owner, json=schedule)
    assert len(result.json()["orders"]) == 2
