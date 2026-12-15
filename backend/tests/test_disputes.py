from base64 import b64encode
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.modules.categories.models import Category
from app.modules.users.models import Profile, User, UserRole


def test_private_dispute_review_and_work_handoff(client: TestClient, db_session: Session) -> None:
    def account(name: str, *, moderator: bool = False, demo: bool = False) -> dict[str, str]:
        user = User(
            email=f"{name}@{'exser.local' if demo else 'example.test'}",
            hashed_password="unused",
            role=UserRole.ADMIN if demo else UserRole.USER,
            can_moderate_disputes=moderator,
            profile=Profile(full_name=name),
        )
        db_session.add(user)
        db_session.commit()
        return {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}

    customer = account("customer")
    provider = account("provider")
    viewer = account("viewer")
    moderator = account("moderator", moderator=True)
    demo_admin = account("admin", moderator=True, demo=True)

    category = Category(name="Уборка", slug="dispute-cleaning")
    db_session.add(category)
    db_session.commit()
    item = client.post(
        "/api/v1/services",
        headers=provider,
        json={
            "category_id": category.id,
            "title": "Уборка квартиры",
            "description": "Уборка на кухне и в ванной",
            "price_min": 2000,
        },
    ).json()

    def start_order() -> int:
        response = client.post(
            "/api/v1/orders",
            headers=customer,
            json={"service_id": item["id"]},
        )
        assert response.status_code == 201
        order_id = response.json()["id"]
        for status in ("CONFIRMED", "IN_PROGRESS"):
            assert (
                client.patch(
                    f"/api/v1/orders/{order_id}/status",
                    headers=provider,
                    json={"status": status},
                ).status_code
                == 200
            )
        return order_id

    order_id = start_order()
    order_url = f"/api/v1/orders/{order_id}"
    url = f"/api/v1/disputes/{order_id}"
    assert client.post(f"{order_url}/submit-work", headers=customer).status_code == 403
    submitted = client.post(f"{order_url}/submit-work", headers=provider).json()
    assert submitted["work_submitted_at"]
    assert client.post(f"{order_url}/submit-work", headers=provider).json() == submitted
    assert client.get(url, headers=customer).json() is None

    with BytesIO() as raw:
        Image.new("RGB", (10, 10), "blue").save(raw, "JPEG")
        encoded = b64encode(raw.getvalue()).decode()
    payload = {"body": "Ванная осталась неубранной.", "photos": [encoded]}
    assert client.post(url, headers=provider, json=payload).status_code == 403
    assert client.post(url, headers=customer, json={"body": "    "}).status_code == 422
    invalid = client.post(url, headers=customer, json={**payload, "photos": ["broken"]})
    assert invalid.status_code == 400
    assert client.get(url, headers=customer).json() is None
    opened = client.post(url, headers=customer, json=payload)
    assert opened.status_code == 201, opened.text
    case = opened.json()
    assert case["status"] == "OPEN" and case["viewer"] == "customer"
    assert case["order"]["status"] == "DISPUTED" and case["order"]["dispute_id"] == case["id"]
    assert client.post(url, headers=customer, json=payload).status_code == 409
    photo = f"{url}/photos/{case['entries'][0]['photo_ids'][0]}"
    for auth in (viewer, demo_admin):
        assert client.get(url, headers=auth).status_code == 403
        assert client.get(photo, headers=auth).status_code == 403
        assert client.get("/api/v1/disputes", headers=auth).status_code == 403
    assert client.get(photo).status_code == 401
    for auth in (customer, provider, moderator):
        fetched = client.get(photo, headers=auth)
        assert fetched.status_code == 200
        assert fetched.headers["content-type"] == "image/jpeg"
        assert fetched.headers["cache-control"] == "private, no-store"
    assert client.get("/api/v1/disputes", headers=moderator).json()[0]["order_id"] == order_id
    actor = db_session.scalar(select(User).where(User.email == "provider@example.test"))
    actor.can_moderate_disputes = True
    db_session.commit()
    assert client.get("/api/v1/disputes", headers=provider).json() == []
    assert (
        client.patch(
            f"{order_url}/status",
            headers=demo_admin,
            json={"status": "CANCELLED"},
        ).status_code
        == 409
    )
    decision = {"outcome": "PARTIAL", "amount": 500, "reason": "Выполнена уборка только на кухне."}
    assert client.post(f"{url}/decision", headers=provider, json=decision).status_code == 403
    clarification = client.post(
        f"{url}/request-info",
        headers=moderator,
        json={"reason": "Уточните, что входило в работу."},
    )
    assert clarification.json()["status"] == "NEEDS_INFO"
    assert (
        client.post(
            f"{url}/reply",
            headers=provider,
            json={"body": "Согласен, уборка ванной не выполнена."},
        ).json()["status"]
        == "OPEN"
    )
    assert (
        client.post(
            f"{url}/decision",
            headers=moderator,
            json={**decision, "amount": 2000},
        ).status_code
        == 400
    )
    result = client.post(f"{url}/decision", headers=moderator, json=decision)
    assert result.status_code == 200, result.text
    assert result.json()["recommended_amount"] == 500
    assert client.get(url, headers=customer).json()["decision_reason"] == decision["reason"]
    assert client.post(f"{url}/decision", headers=moderator, json=decision).status_code == 409
    assert client.post(f"{url}/reply", headers=customer, json=payload).status_code == 409
    assert client.get("/api/v1/disputes", headers=moderator).json() == []
    assert (
        client.get("/api/v1/disputes?resolved=true", headers=moderator).json()[0]["id"]
        == case["id"]
    )

    later_id = start_order()
    assert (
        client.post(f"/api/v1/orders/{later_id}/submit-work", headers=provider).status_code == 200
    )
    assert (
        client.patch(
            f"/api/v1/orders/{later_id}/status",
            headers=customer,
            json={"status": "COMPLETED"},
        ).status_code
        == 200
    )
    assert (
        client.post(f"/api/v1/disputes/{later_id}", headers=customer, json=payload).status_code
        == 201
    )
    assert (
        client.get(
            f"/api/v1/disputes/{later_id}/photos/{case['entries'][0]['photo_ids'][0]}",
            headers=customer,
        ).status_code
        == 404
    )
    completed = client.post(
        f"/api/v1/disputes/{later_id}/decision",
        headers=moderator,
        json={"outcome": "FULL", "reason": "Исправить недостатки не удалось."},
    ).json()
    assert completed["recommended_amount"] == 2000 and completed["order"]["status"] == "COMPLETED"
