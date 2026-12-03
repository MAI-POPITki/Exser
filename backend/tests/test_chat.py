from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.chat.models import Chat
from app.modules.chat.schemas import ChatCreateRequest
from app.modules.chat.service import open_chat
from app.modules.users.models import User, UserRole


@dataclass
class Party:
    id: int
    headers: dict[str, str]


@pytest.fixture
def scenario(client: TestClient) -> tuple[Party, Party, Party, dict[str, dict[str, int]]]:
    def register(name: str) -> Party:
        res = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"{name}@exser.test",
                "password": "Password123!",
                "full_name": name,
            },
        )
        assert res.status_code == 201
        data = res.json()
        return Party(data["user"]["id"], {"Authorization": f"Bearer {data['access_token']}"})

    customer, provider, outsider = [register(name) for name in ("customer", "provider", "outsider")]
    category_id = client.get("/api/v1/categories").json()[0]["id"]
    company = client.post(
        "/api/v1/companies",
        headers=provider.headers,
        json={
            "name": "Чат Сервис",
        },
    ).json()
    contexts = {}
    for prefix, company_id in (("", None), ("company_", company["id"])):
        res = client.post(
            "/api/v1/services",
            headers=provider.headers,
            json={
                "category_id": category_id,
                "company_id": company_id,
                "title": "Ремонт крана",
                "description": "Помощь с ремонтом смесителя",
                "price_min": 1000,
            },
        )
        assert res.status_code == 201
        service_id = res.json()["id"]
        contexts[f"{prefix}service"] = {"service_id": service_id}
        order = client.post(
            "/api/v1/orders", headers=customer.headers, json={"service_id": service_id}
        )
        assert order.status_code == 201
        contexts[f"{prefix}order"] = {"order_id": order.json()["id"]}
        task = client.post(
            "/api/v1/tasks",
            headers=customer.headers,
            json={
                "category_id": category_id,
                "title": "Починить кран",
                "description": "Капает кран дома",
            },
        )
        assert task.status_code == 201
        application = client.post(
            f"/api/v1/tasks/{task.json()['id']}/applications",
            headers=provider.headers,
            json={
                "company_id": company_id,
                "proposed_price": 1000,
                "message": "Помогу с ремонтом",
            },
        )
        assert application.status_code == 201
        contexts[f"{prefix}application"] = {"application_id": application.json()["id"]}
    return customer, provider, outsider, contexts


@pytest.fixture(autouse=True)
def category(db_session: Session) -> None:
    from app.modules.categories.models import Category

    db_session.add(Category(slug="chat-plumbing", name="Сантехника"))
    db_session.commit()


@pytest.mark.parametrize(
    "context_name",
    [
        "service",
        "company_service",
        "order",
        "company_order",
        "application",
        "company_application",
    ],
)
def test_context_participants_and_private_replies(
    client: TestClient, scenario, context_name
) -> None:
    customer, provider, outsider, contexts = scenario
    context = contexts[context_name]
    res = client.post("/api/v1/chats", headers=customer.headers, json=context)
    assert res.status_code == 200
    chat_id = res.json()["id"]
    assert res.json()["peer"] == {"id": provider.id, "name": "provider"}
    assert (
        client.post("/api/v1/chats", headers=customer.headers, json=context).json()["id"] == chat_id
    )
    if "service" not in context_name:
        assert (
            client.post("/api/v1/chats", headers=provider.headers, json=context).json()["id"]
            == chat_id
        )
        assert (
            client.post("/api/v1/chats", headers=outsider.headers, json=context).status_code == 403
        )
    assert (
        client.get(f"/api/v1/chats/{chat_id}", headers=provider.headers).json()["peer"]["id"]
        == customer.id
    )

    for party, text in (
        (customer, "  Здравствуйте! Когда сможете приехать?  "),
        (provider, "Завтра в 10:00, удобно?"),
    ):
        sent = client.post(
            f"/api/v1/chats/{chat_id}/messages", headers=party.headers, json={"body": text}
        )
        assert sent.status_code == 201
        assert sent.json()["sender_id"] == party.id
        assert sent.json()["body"] == text.strip()

    history = client.get(f"/api/v1/chats/{chat_id}/messages", headers=customer.headers).json()
    assert len(history["items"]) == 2
    assert history["items"][1]["body"] == "Завтра в 10:00, удобно?"
    inbox = client.get("/api/v1/chats", headers=provider.headers).json()
    assert inbox["total"] == 1
    assert inbox["items"][0]["last_message"]["id"] == history["items"][-1]["id"]
    assert client.get("/api/v1/chats", headers=outsider.headers).json()["items"] == []
    for endpoint in (f"/api/v1/chats/{chat_id}", f"/api/v1/chats/{chat_id}/messages"):
        assert client.get(endpoint, headers=outsider.headers).status_code == 403
        assert client.get(endpoint).status_code == 401
    assert (
        client.post(
            f"/api/v1/chats/{chat_id}/messages",
            headers=outsider.headers,
            json={"body": "Постороннее сообщение"},
        ).status_code
        == 403
    )


def test_message_validation_pagination_and_admin_privacy(
    client: TestClient,
    db_session: Session,
    scenario,
) -> None:
    customer, provider, outsider, contexts = scenario
    chat_id = client.post(
        "/api/v1/chats", headers=customer.headers, json=contexts["service"]
    ).json()["id"]
    url = f"/api/v1/chats/{chat_id}/messages"
    for payload in (
        {"body": " \n\t "},
        {"body": "a" * 4001},
        {"body": "Подмена автора", "sender_id": provider.id},
    ):
        assert client.post(url, headers=customer.headers, json=payload).status_code == 422
    ids = []
    for i in range(6):
        res = client.post(url, headers=customer.headers, json={"body": f"Сообщение {i}"})
        assert res.status_code == 201
        ids.append(res.json()["id"])
    latest = client.get(url, headers=provider.headers, params={"limit": 2}).json()
    assert [m["id"] for m in latest["items"]] == ids[-2:]
    assert latest["has_more"] is True
    older = client.get(
        url, headers=provider.headers, params={"before_id": ids[-2], "limit": 2}
    ).json()
    assert [m["id"] for m in older["items"]] == ids[2:4]
    newer = client.get(
        url, headers=provider.headers, params={"after_id": ids[1], "limit": 2}
    ).json()
    assert [m["id"] for m in newer["items"]] == ids[2:4]
    assert newer["has_more"] is True
    assert (
        client.get(
            url, headers=provider.headers, params={"before_id": 1, "after_id": 1}
        ).status_code
        == 400
    )
    assert client.get(url, headers=provider.headers, params={"limit": 101}).status_code == 422
    assert (
        client.get(url, headers=provider.headers, params={"after_id": ids[-1]}).json()["items"]
        == []
    )
    admin = db_session.get(User, outsider.id)
    admin.role = UserRole.ADMIN
    db_session.commit()
    assert client.get(url, headers=outsider.headers).status_code == 403
    assert client.get("/api/v1/chats", headers=outsider.headers).json()["total"] == 0


def test_context_validation_and_history_survives_service_deletion(
    client: TestClient,
    db_session: Session,
    scenario,
) -> None:
    customer, provider, _, contexts = scenario
    for payload in (
        {},
        {"service_id": 1, "order_id": 1},
        {"service_id": 0},
        {"service_id": 1, "provider_id": provider.id},
    ):
        assert (
            client.post("/api/v1/chats", headers=customer.headers, json=payload).status_code == 422
        )
    assert (
        client.post(
            "/api/v1/chats", headers=customer.headers, json={"service_id": 999999}
        ).status_code
        == 404
    )
    for key in ("service", "company_service"):
        assert (
            client.post("/api/v1/chats", headers=provider.headers, json=contexts[key]).status_code
            == 400
        )
    chat_id = client.post(
        "/api/v1/chats", headers=customer.headers, json=contexts["service"]
    ).json()["id"]
    url = f"/api/v1/chats/{chat_id}/messages"
    client.post(url, headers=customer.headers, json={"body": "Сохраните переписку"})
    service_id = contexts["service"]["service_id"]
    assert (
        client.delete(f"/api/v1/services/{service_id}", headers=provider.headers).status_code == 204
    )
    db_session.expire_all()
    detail = client.get(f"/api/v1/chats/{chat_id}", headers=provider.headers).json()
    assert detail["service_id"] is None
    assert detail["title"] == "Ремонт крана"
    assert (
        client.get(url, headers=provider.headers).json()["items"][0]["body"]
        == "Сохраните переписку"
    )
    assert (
        client.post(url, headers=provider.headers, json={"body": "История доступна"}).status_code
        == 201
    )


def test_concurrent_open_does_not_duplicate_chat(db_session: Session, scenario) -> None:
    customer, provider, _, contexts = scenario
    payload = ChatCreateRequest(**contexts["order"])

    def open_as(user_id: int) -> int:
        with Session(bind=db_session.bind) as session:
            user = session.get(User, user_id)
            return open_chat(session, payload, user).id

    with ThreadPoolExecutor(max_workers=4) as executor:
        ids = list(executor.map(open_as, [customer.id, provider.id] * 2))
    assert len(set(ids)) == 1
    assert len(db_session.scalars(select(Chat)).all()) == 1
