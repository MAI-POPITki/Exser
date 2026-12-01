import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.categories.models import Category
from app.modules.companies.models import Company
from app.modules.services.models import Service
from scripts.seed import seed_database


def _register_and_get_token(client: TestClient, email: str, full_name: str) -> tuple[str, int]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": full_name,
            "district": "Центральный",
            "is_provider": True,
        },
    )
    assert res.status_code == 201
    data = res.json()
    return data["access_token"], data["user"]["id"]


def test_company_crud_and_idor(client: TestClient) -> None:
    owner_token, _ = _register_and_get_token(client, "owner@exser.test", "Владелец")
    other_token, _ = _register_and_get_token(client, "other@exser.test", "Чужой")

    create_res = client.post(
        "/api/v1/companies",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "name": "Сервис Плюс",
            "description": "Бытовые услуги в центре",
            "district": "Центральный",
            "inn_or_requisites": "ИНН 7700112233",
        },
    )
    assert create_res.status_code == 201
    company_id = create_res.json()["id"]

    # Non-owner cannot edit company (IDOR check)
    idor_res = client.patch(
        f"/api/v1/companies/{company_id}",
        headers={"Authorization": f"Bearer {other_token}"},
        json={"name": "Взломанное имя"},
    )
    assert idor_res.status_code == 403
    assert idor_res.json()["code"] == "FORBIDDEN"

    # Owner can edit company
    patch_res = client.patch(
        f"/api/v1/companies/{company_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"name": "Сервис Плюс Про"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["name"] == "Сервис Плюс Про"

    # Public detail & catalog
    detail_res = client.get(f"/api/v1/companies/{company_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["services"] == []

    list_res = client.get("/api/v1/companies", params={"q": "Плюс"})
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1


def test_service_crud_and_idor(client: TestClient, db_session: Session) -> None:
    cat = Category(slug="plumbing", name="Сантехника", description="Трубы и краны")
    db_session.add(cat)
    db_session.commit()
    db_session.refresh(cat)

    owner_token, owner_id = _register_and_get_token(client, "master@exser.test", "Мастер Иван")
    other_token, _ = _register_and_get_token(client, "stranger@exser.test", "Посторонний")

    # Owner creates a company
    comp_res = client.post(
        "/api/v1/companies",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"name": "ТрубоСервис", "district": "Северный"},
    )
    assert comp_res.status_code == 201
    company_id = comp_res.json()["id"]

    # Stranger cannot create service for owner's company
    bad_comp_svc = client.post(
        "/api/v1/services",
        headers={"Authorization": f"Bearer {other_token}"},
        json={
            "category_id": cat.id,
            "company_id": company_id,
            "title": "Чужая услуга",
            "description": "Попытка создать услугу от чужой компании",
            "price_min": 1000,
        },
    )
    assert bad_comp_svc.status_code == 403

    # Owner creates personal service
    svc_res = client.post(
        "/api/v1/services",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "category_id": cat.id,
            "title": "Ремонт крана",
            "description": "Быстрая замена прокладки и картриджа смесителя",
            "price_min": 1200,
            "price_max": 2000,
            "district": "Центральный",
        },
    )
    assert svc_res.status_code == 201
    svc_data = svc_res.json()
    svc_id = svc_data["id"]
    assert svc_data["provider"]["type"] == "user"
    assert svc_data["provider"]["id"] == owner_id

    # Public user profile now includes this service
    pub_user = client.get(f"/api/v1/users/{owner_id}")
    assert pub_user.status_code == 200
    assert len(pub_user.json()["services"]) == 1
    assert pub_user.json()["services"][0]["id"] == svc_id

    # Stranger cannot edit or delete service (IDOR check)
    assert (
        client.patch(
            f"/api/v1/services/{svc_id}",
            headers={"Authorization": f"Bearer {other_token}"},
            json={"price_min": 100},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/services/{svc_id}",
            headers={"Authorization": f"Bearer {other_token}"},
        ).status_code
        == 403
    )

    # Owner updates and deletes service
    upd_res = client.patch(
        f"/api/v1/services/{svc_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"price_min": 1500, "is_available": False},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["price_min"] == 1500
    assert upd_res.json()["is_available"] is False

    del_res = client.delete(
        f"/api/v1/services/{svc_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert del_res.status_code == 204
    assert client.get(f"/api/v1/services/{svc_id}").status_code == 404


def test_service_owner_xor_db_constraint(client: TestClient, db_session: Session) -> None:
    cat = Category(slug="cleaning", name="Клининг")
    db_session.add(cat)
    db_session.commit()
    db_session.refresh(cat)

    _, user_id = _register_and_get_token(client, "xor@exser.test", "XOR User")
    company = Company(owner_id=user_id, name="XOR Company")
    db_session.add(company)
    db_session.commit()
    db_session.refresh(company)

    # Case 1: neither provider_user_id nor company_id
    svc_none = Service(
        category_id=cat.id,
        provider_user_id=None,
        company_id=None,
        title="Без владельца",
        description="Нарушает XOR-ограничение БД",
        price_min=500,
    )
    db_session.add(svc_none)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Case 2: both provider_user_id and company_id
    svc_both = Service(
        category_id=cat.id,
        provider_user_id=user_id,
        company_id=company.id,
        title="Два владельца",
        description="Также нарушает XOR-ограничение БД",
        price_min=500,
    )
    db_session.add(svc_both)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_seed_idempotency_and_services_search_filters(
    client: TestClient, db_session: Session
) -> None:
    first_counts = seed_database(db_session)
    second_counts = seed_database(db_session)

    assert first_counts == second_counts
    assert first_counts["categories"] == 8
    assert first_counts["users"] == 18
    assert first_counts["companies"] == 5
    assert first_counts["services"] == 30

    # Verify demo .local accounts can log in
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@exser.local", "password": "Password123!"},
    )
    assert admin_login.status_code == 200
    assert admin_login.json()["user"]["role"] == "ADMIN"

    # 1. Text search
    res_q = client.get("/api/v1/services", params={"q": "смесителя"})
    assert res_q.status_code == 200
    assert res_q.json()["total"] >= 1
    assert any("смесителя" in item["title"].lower() for item in res_q.json()["items"])

    # 2. Category filter
    cats = client.get("/api/v1/categories").json()
    cleaning_cat = next(c for c in cats if c["slug"] == "cleaning")
    res_cat = client.get("/api/v1/services", params={"category_id": cleaning_cat["id"]})
    assert res_cat.status_code == 200
    assert res_cat.json()["total"] == 4
    assert all(item["category_id"] == cleaning_cat["id"] for item in res_cat.json()["items"])

    # 3. Price range filter + price_asc sorting
    res_price = client.get(
        "/api/v1/services",
        params={"min_price": 1000, "max_price": 2000, "sort_by": "price_asc"},
    )
    assert res_price.status_code == 200
    prices = [item["price_min"] for item in res_price.json()["items"]]
    assert len(prices) > 0
    assert all(1000 <= p <= 2000 for p in prices)
    assert prices == sorted(prices)

    # 4. Provider type filter (company vs user)
    res_comp = client.get("/api/v1/services", params={"provider_type": "company", "page_size": 50})
    assert res_comp.status_code == 200
    assert res_comp.json()["total"] == 12
    assert all(item["provider"]["type"] == "company" for item in res_comp.json()["items"])

    res_user = client.get("/api/v1/services", params={"provider_type": "user", "page_size": 50})
    assert res_user.status_code == 200
    assert res_user.json()["total"] == 18
    assert all(item["provider"]["type"] == "user" for item in res_user.json()["items"])

    # 5. Min rating filter + rating_desc sorting
    res_rating = client.get(
        "/api/v1/services",
        params={"min_rating": 4.9, "sort_by": "rating_desc"},
    )
    assert res_rating.status_code == 200
    ratings = [item["provider"]["rating"] for item in res_rating.json()["items"]]
    assert len(ratings) > 0
    assert all(r >= 4.9 for r in ratings)
    assert ratings == sorted(ratings, reverse=True)

    # 6. Availability & district filter + pagination
    res_avail = client.get(
        "/api/v1/services",
        params={"district": "Центральный", "is_available": True, "page": 1, "page_size": 3},
    )
    assert res_avail.status_code == 200
    avail_data = res_avail.json()
    assert len(avail_data["items"]) == 3
    assert all(item["is_available"] is True for item in avail_data["items"])
    assert all("центральный" in (item["district"] or "").lower() for item in avail_data["items"])
