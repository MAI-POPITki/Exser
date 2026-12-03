from base64 import b64encode
from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.modules.categories.models import Category


@pytest.fixture
def marketplace(client: TestClient, db_session: Session):
    category = Category(name="Уборка", slug="cleaning-test")
    db_session.add(category)
    db_session.commit()
    accounts = []
    for name in ("provider", "customer", "outsider"):
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"{name}@exser.test",
                "password": "Password123!",
                "full_name": name,
                "is_provider": name == "provider",
            },
        )
        assert response.status_code == 201
        out = response.json()
        accounts.append((out["user"]["id"], {"Authorization": f"Bearer {out['access_token']}"}))
    return category.id, accounts


def publish_service(client, category_id, headers, title="Уборка рядом", **extra):
    response = client.post(
        "/api/v1/services",
        headers=headers,
        json={
            "category_id": category_id,
            "title": title,
            "description": "Уборка квартиры в выходные",
            "price_min": 1000,
            "duration_minutes": 60,
            **extra,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_private_photo_and_read_cursors(client, marketplace):
    category_id, [(_, provider), (_, customer), (_, outsider)] = marketplace
    svc = publish_service(client, category_id, provider)
    chat = client.post("/api/v1/chats", headers=customer, json={"service_id": svc}).json()
    messages = f"/api/v1/chats/{chat['id']}/messages"
    read = f"/api/v1/chats/{chat['id']}/read"
    jpeg = BytesIO()
    Image.new("RGB", (10, 10), "blue").save(jpeg, "JPEG")
    encoded = b64encode(jpeg.getvalue()).decode()
    response = client.post(messages, headers=customer, json={"photo": encoded})
    assert response.status_code == 201, response.text
    message = response.json()
    assert message["has_photo"] and message["body"] == "" and "photo" not in message
    photo = f"{messages}/{message['id']}/photo"
    assert client.get(photo, headers=outsider).status_code == 403
    response = client.get(photo, headers=provider)
    assert response.headers["cache-control"] == "private, no-store"
    with Image.open(BytesIO(response.content)) as file:
        assert file.size == (10, 10)
    unread = "/api/v1/chats/unread"
    assert client.get(unread, headers=customer).json() == {"unread_count": 0}
    assert client.get(unread, headers=provider).json() == {"unread_count": 1}
    inbox = client.get("/api/v1/chats", headers=provider).json()["items"][0]
    assert inbox["unread_count"] == 1
    assert client.put(read, headers=outsider, json={"message_id": message["id"]}).status_code == 403
    assert client.put(read, headers=provider, json={"message_id": message["id"]}).status_code == 204
    assert client.get(unread, headers=provider).json() == {"unread_count": 0}
    assert (
        client.get("/api/v1/chats", headers=provider).json()["items"][0]["updated_at"]
        == (inbox["updated_at"])
    )
    reply = client.post(messages, headers=customer, json={"body": "Второе сообщение"}).json()
    assert client.put(read, headers=provider, json={"message_id": reply["id"]}).status_code == 204
    assert client.put(read, headers=provider, json={"message_id": message["id"]}).status_code == 204
    assert client.get(unread, headers=provider).json() == {"unread_count": 0}

    task_data = {
        "category_id": category_id,
        "title": "Убрать квартиру",
        "description": "Нужна уборка после ремонта",
    }
    invalid = client.post("/api/v1/tasks", headers=customer, json={**task_data, "photos": ["bad"]})
    assert invalid.status_code == 400
    assert client.get("/api/v1/tasks").json()["total"] == 0
    task = client.post("/api/v1/tasks", headers=customer, json={**task_data, "photos": [encoded]})
    assert task.status_code == 201, task.text
    data = task.json()
    assert len(data["photo_ids"]) == 1
    url = f"/api/v1/tasks/{data['id']}/photos/{data['photo_ids'][0]}"
    assert client.get(url).headers["content-type"] == "image/jpeg"
    assert client.delete(f"/api/v1/tasks/{data['id']}", headers=customer).status_code == 204
    assert client.get(url).status_code == 404
    assert (
        client.get(f"/api/v1/tasks/{data['id']+1}/photos/{data['photo_ids'][0]}").status_code == 404
    )


def test_favorites_are_private_and_search_uses_radius(client, marketplace):
    category_id, [(provider_id, provider), (_, customer), (_, outsider)] = marketplace
    svc = publish_service(client, category_id, provider, latitude=55.75, longitude=37.62)
    publish_service(
        client, category_id, provider, "Дальняя уборка", latitude=55.88, longitude=37.62
    )
    publish_service(client, category_id, provider, "Услуга без точки")
    response = client.get(
        "/api/v1/services",
        params={
            "near_lat": 55.75,
            "near_lon": 37.62,
            "radius_km": 3,
        },
    )
    assert response.status_code == 200, response.text
    assert [item["id"] for item in response.json()["items"]] == [svc]
    assert response.json()["items"][0]["distance_km"] == 0
    assert client.get("/api/v1/services", params={"near_lat": 55.75}).status_code == 400
    for kind, target in [("service", svc), ("provider", provider_id)]:
        path = f"/api/v1/favorites/{kind}/{target}"
        assert client.put(path, headers=customer).status_code == 204
        assert client.put(path, headers=customer).status_code == 204
    assert len(client.get("/api/v1/favorites", headers=customer).json()) == 2
    assert client.get("/api/v1/favorites", headers=outsider).json() == []
    assert client.delete(f"/api/v1/services/{svc}", headers=provider).status_code == 204
    assert [x["kind"] for x in client.get("/api/v1/favorites", headers=customer).json()] == [
        "provider"
    ]


def test_calendar_reservation_conflict_and_cancellation(client, marketplace):
    category_id, [(_, provider), (_, customer), (_, outsider)] = marketplace
    svc = publish_service(client, category_id, provider)
    other_svc = publish_service(client, category_id, outsider)
    start = datetime.now(UTC) + timedelta(days=1)
    end = start + timedelta(hours=2)
    payload = {"starts_at": start.isoformat(), "ends_at": end.isoformat()}
    slot = client.post("/api/v1/availability/me", headers=provider, json=payload)
    assert slot.status_code == 201, slot.text
    slot_id = slot.json()["id"]
    assert client.post("/api/v1/availability/me", headers=provider, json=payload).status_code == 409
    visible = f"/api/v1/availability/services/{svc}"
    assert client.get(visible).json()[0]["id"] == slot_id
    assert client.delete(f"/api/v1/availability/me/{slot_id}", headers=outsider).status_code == 404
    wrong_owner = client.post(
        "/api/v1/orders",
        headers=customer,
        json={
            "service_id": other_svc,
            "availability_slot_id": slot_id,
        },
    )
    assert wrong_owner.status_code == 409
    order_data = {"service_id": svc, "availability_slot_id": slot_id}
    order = client.post("/api/v1/orders", headers=customer, json=order_data)
    assert order.status_code == 201, order.text
    order_id = order.json()["id"]
    assert datetime.fromisoformat(order.json()["scheduled_at"]) == start
    assert client.get(visible).json() == []
    assert client.post("/api/v1/orders", headers=outsider, json=order_data).status_code == 409
    assert client.delete(f"/api/v1/availability/me/{slot_id}", headers=provider).status_code == 409
    assert (
        client.patch(
            f"/api/v1/orders/{order_id}/status",
            headers=customer,
            json={
                "status": "CANCELLED",
            },
        ).status_code
        == 200
    )
    assert client.get(visible).json()[0]["id"] == slot_id
    assert client.post("/api/v1/orders", headers=outsider, json=order_data).status_code == 201
