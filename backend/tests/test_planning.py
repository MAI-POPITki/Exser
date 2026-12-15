import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError
from app.modules.applications.models import Application
from app.modules.applications.service import accept_application
from app.modules.orders.models import Order
from app.modules.tasks.models import Task
from app.modules.users.models import User
from scripts.seed import seed_database
from tests.test_marketplace_features import publish_service

root = "/api/v1"


def test_concurrent_accept(db_session):
    seed_database(db_session)
    task_id = db_session.scalar(
        select(Application.task_id).group_by(Application.task_id).having(func.count() > 1)
    )
    ids = db_session.scalars(select(Application.id).where(Application.task_id == task_id)).all()
    owner = db_session.get(Task, task_id).customer_id
    barrier = Barrier(2)

    def accept(i):
        with Session(bind=db_session.bind, expire_on_commit=False) as db:

            @event.listens_for(db.connection(), "before_cursor_execute")
            def sync(conn, cursor, stmt, *args):
                if "FOR UPDATE" in stmt:
                    barrier.wait(10)

            try:
                accept_application(db, i, db.get(User, owner))
                return 200
            except ConflictError:
                return 409

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(accept, ids[:2])) == [200, 409]
    assert len(db_session.scalars(select(Order).where(Order.task_id == task_id)).all()) == 1


def test_browser_rotation_logout(client):
    web = {"X-Exser-Client": "web"}
    data = {"email": "web@example.com", "password": "Password123!", "full_name": "Test"}
    r = client.post(root + "/auth/register", headers=web, json=data)
    assert r.json()["refresh_token"] == ""
    assert "HttpOnly" in r.headers["set-cookie"]
    old = client.cookies["exser_refresh"]
    assert (
        client.post(
            root + "/auth/refresh", headers={**web, "Origin": "https://other.invalid"}
        ).status_code
        == 403
    )
    assert client.post(root + "/auth/refresh", headers=web).status_code == 200
    assert client.post(root + "/auth/refresh", json={"refresh_token": old}).status_code == 401
    assert client.post(root + "/auth/logout", headers=web).status_code == 204
    assert client.post(root + "/auth/refresh", headers=web).status_code == 401


def slot(client, provider, service, start, **extra):
    result = client.post(
        root + "/availability/me",
        headers=provider,
        json=dict(
            starts_at=start.isoformat(),
            ends_at=(start + timedelta(hours=1)).isoformat(),
            service_id=service,
            discount_pct=20,
            **extra,
        ),
    )
    assert result.status_code == 201, result.text
    return result.json()["id"]


def test_smartday(client, marketplace):
    cat, [(_, provider), (_, customer), (_, other)] = marketplace
    a = publish_service(client, cat, provider, "Замена смесителя")
    b = publish_service(client, cat, provider)
    assert client.get(root + "/services", params={"q": "течёт кран"}).json()["items"][0]["id"] == a
    start = datetime.now(UTC) + timedelta(days=2)
    first = slot(client, provider, a, start)
    second = slot(client, provider, b, start + timedelta(minutes=90))
    assert len(client.get(root + "/availability/offers").json()) == 2
    params = dict(
        service_ids=[a, b],
        starts_at=start.isoformat(),
        ends_at=(start + timedelta(hours=3)).isoformat(),
        budget=1600,
    )

    def preview(**extra):
        return client.post(root + "/smartday/preview", headers=customer, json={**params, **extra})

    assert preview(budget=1599).status_code == 409
    assert preview(buffer=31).status_code == 409
    assert preview().json()["total"] == 1600
    data = dict(**params, slots={a: first, b: second}, prices={a: 800, b: 800}, key=str(uuid4()))
    url = root + "/smartday/confirm"
    assert (
        client.post(url, headers=customer, json={**data, "prices": {a: 1, b: 800}}).status_code
        == 409
    )
    assert client.get(root + "/orders/me", headers=customer).json() == []
    ids = client.post(url, headers=customer, json=data).json()["order_ids"]
    assert len(ids) == 2
    assert client.post(url, headers=customer, json=data).json()["order_ids"] == ids
    assert client.post(url, headers=other, json=data).status_code == 409
    assert client.get(root + "/availability/offers").json() == []


def test_team_shift(client, marketplace):
    cat, [(_, owner), (_, customer), (worker, master)] = marketplace
    company = client.post(
        root + "/companies", headers=owner, json={"name": "Дом", "inn_or_requisites": "private"}
    ).json()["id"]
    assert "inn_or_requisites" not in client.get(f"{root}/companies/{company}").json()
    path = f"{root}/team/{company}"
    payload = dict(user_id=worker, role="master")
    assert client.put(path, headers=customer, json=payload).status_code == 403
    assert client.put(path, headers=owner, json=payload).status_code == 200
    svc = publish_service(client, cat, owner, company_id=company)
    sid = slot(client, master, svc, datetime.now(UTC) + timedelta(days=1), company_id=company)
    book = dict(service_id=svc, availability_slot_id=sid, expected_price=800)
    order = client.post(root + "/orders", headers=customer, json=book).json()
    assert order["assigned_id"] == worker
    assert client.get(root + "/team", headers=master).json()[0]["orders"][0]["id"] == order["id"]
    assert (
        client.put(path, headers=owner, json=dict(user_id=worker, role="remove")).status_code == 200
    )
    assert client.get(root + "/team", headers=master).json() == []


def test_together(client, marketplace):
    cat, [(_, provider), (_, customer), (_, other)] = marketplace
    svc = publish_service(client, cat, provider)
    start = datetime.now(UTC) + timedelta(days=2)
    url = root + "/together"
    ids = []
    for i, who in enumerate([customer, other]):
        o = client.post(
            root + "/orders",
            headers=who,
            json=dict(service_id=svc, scheduled_at=(start + timedelta(minutes=90 * i)).isoformat()),
        ).json()
        ids.append(o["id"])
        assert (
            client.put(
                f"{url}/{o['id']}", headers=who, json=dict(lat=55.7, lon=37.6 + i * 0.001)
            ).status_code
            == 200
        )
    assert not client.get(url, headers=customer).json()["pairs"]
    assert client.get(url, headers=provider).json()["pairs"][0]["ids"] == ids
    assert client.put(url + "/pair", headers=provider, json=dict(ids=ids)).status_code == 200
    assert client.get(url, headers=other).json()["orders"][0]["grouped"]
    assert client.put(f"{url}/{ids[0]}", headers=customer).status_code == 200
    assert not client.get(url, headers=other).json()["orders"][0]["grouped"]


def test_remote_draft(client, marketplace, monkeypatch):
    _, [(_, headers), *rest] = marketplace
    monkeypatch.setattr(get_settings(), "AI_API_KEY", "test")
    replies = iter(
        [
            {"safe": True},
            dict(
                title="Уборка",
                description="Генеральная уборка",
                category_slug="cleaning-test",
                estimated_budget=1500,
                checklist=[],
            ),
            {},
        ]
    )

    def fake(*args, **kwargs):
        return {"choices": [{"message": {"content": json.dumps(next(replies))}}]}

    monkeypatch.setattr("app.modules.ai.remote.post", fake)

    def draft():
        return client.post(
            root + "/ai/generate-task", headers=headers, json={"prompt": "убрать кухню"}
        )

    assert draft().json()["estimated_budget"] == 1500
    assert draft().status_code == 503


def test_expired_discount_and_future_order(client, marketplace, db_session):
    from app.modules.marketplace.models import AvailabilitySlot

    cat, [(_, provider), (_, customer), _] = marketplace
    service = publish_service(client, cat, provider)
    now = datetime.now(UTC)
    sid = slot(client, provider, service, now + timedelta(days=2))
    db_session.get(AvailabilitySlot, sid).expires_at = now - timedelta(seconds=10)
    db_session.commit()
    assert client.get(root + "/availability/offers").json() == []
    payload = dict(service_id=service, availability_slot_id=sid, expected_price=800)
    assert client.post(root + "/orders", headers=customer, json=payload).status_code == 409
    payload["expected_price"] = 1000
    assert client.post(root + "/orders", headers=customer, json=payload).json()["price"] == 1000
    assert (
        client.post(
            root + "/orders",
            headers=customer,
            json=dict(service_id=service, scheduled_at=now.isoformat()),
        ).status_code
        == 400
    )


def test_parallel_reviews(client, marketplace, db_session):
    from app.modules.orders.models import OrderStatus
    from app.modules.reviews.schemas import ReviewCreateRequest
    from app.modules.reviews.service import create_review
    from app.modules.users.models import Profile

    cat, [(uid, provider), (a, customer), (b, other)] = marketplace
    service = publish_service(client, cat, provider)
    ids = [
        client.post(root + "/orders", headers=auth, json=dict(service_id=service)).json()["id"]
        for auth in (customer, other)
    ]
    for i in ids:
        db_session.get(Order, i).status = OrderStatus.COMPLETED
    db_session.commit()
    barrier = Barrier(2)

    def write(args):
        oid, user_id, rating = args
        with Session(bind=db_session.bind, expire_on_commit=False) as db:
            user = db.get(User, user_id)
            barrier.wait(10)
            create_review(db, user, ReviewCreateRequest(order_id=oid, rating=rating))

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(write, [(ids[0], a, 3), (ids[1], b, 5)]))
    profile = db_session.scalar(
        select(Profile).where(Profile.user_id == uid).execution_options(populate_existing=True)
    )
    assert profile.reviews_count == 2 and profile.rating == 4


def test_dispatcher_assignment_and_schedule(client, marketplace):
    cat, [(_, owner), (customer_id, customer), (worker, master)] = marketplace
    company = client.post(root + "/companies", headers=owner, json={"name": "Сервис"}).json()["id"]
    path = f"{root}/team/{company}"
    for uid, role in [(worker, "master"), (customer_id, "dispatcher")]:
        result = client.put(path, headers=owner, json=dict(user_id=uid, role=role))
        assert result.status_code == 200
    svc = publish_service(client, cat, owner, company_id=company)
    start = datetime.now(UTC) + timedelta(days=2)
    for expected in [200, 409]:
        order = client.post(
            root + "/orders",
            headers=customer,
            json=dict(service_id=svc, scheduled_at=start.isoformat()),
        ).json()
        url = f"{path}/orders/{order['id']}?user_id={worker}"
        assert client.put(url, headers=master).status_code == 403
        assert client.put(url, headers=customer).status_code == expected
    result = client.post(
        root + "/availability/me",
        headers=master,
        json=dict(starts_at=start.isoformat(), ends_at=(start + timedelta(hours=1)).isoformat()),
    )
    assert result.status_code == 409
