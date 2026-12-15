from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.modules.categories.models import Category
from app.modules.users.models import Profile, User, UserRole


def _register(client: TestClient, email: str, full_name: str) -> tuple[str, int]:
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


def _create_admin_and_login(client: TestClient, db_session: Session) -> str:
    admin = User(
        email="admin@exser.local",
        hashed_password=hash_password("Password123!"),
        role=UserRole.ADMIN,
        is_active=True,
        is_verified=True,
    )
    profile = Profile(user=admin, full_name="Администратор", district="Центральный")
    db_session.add(admin)
    db_session.add(profile)
    db_session.commit()

    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@exser.local", "password": "Password123!"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def test_full_task_application_order_state_machine_and_review_flow(
    client: TestClient, db_session: Session
) -> None:
    cat = Category(slug="plumbing", name="Сантехника", description="Ремонт труб")
    db_session.add(cat)
    db_session.commit()
    db_session.refresh(cat)

    cust_token, cust_id = _register(client, "cust@exser.local", "Заказчик Мария")
    prov1_token, prov1_id = _register(client, "prov1@exser.local", "Мастер Алексей")
    prov2_token, _ = _register(client, "prov2@exser.local", "Компания Мастер")
    outsider_token, _ = _register(client, "outsider@exser.local", "Посторонний")

    # 1. Customer creates task
    task_res = client.post(
        "/api/v1/tasks",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={
            "category_id": cat.id,
            "title": "Починить кран на кухне",
            "description": "Подтекает смеситель, нужна замена картриджа и прокладок.",
            "budget": 2000,
            "district": "Центральный",
        },
    )
    assert task_res.status_code == 201
    task_id = task_res.json()["id"]
    assert task_res.json()["status"] == "OPEN"

    # IDOR check: another user cannot edit or delete task
    assert (
        client.patch(
            f"/api/v1/tasks/{task_id}",
            headers={"Authorization": f"Bearer {prov1_token}"},
            json={"budget": 99999},
        ).status_code
        == 403
    )

    # Customer cannot apply to own task
    own_app = client.post(
        f"/api/v1/tasks/{task_id}/applications",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={"proposed_price": 1500, "message": "Откликаюсь сам на себя"},
    )
    assert own_app.status_code == 400
    assert own_app.json()["code"] == "CANNOT_APPLY_OWN_TASK"

    # 2. Two providers apply (prov1 as user, prov2 via company)
    comp_res = client.post(
        "/api/v1/companies",
        headers={"Authorization": f"Bearer {prov2_token}"},
        json={"name": "СантехПро", "district": "Центральный"},
    )
    assert comp_res.status_code == 201
    company_id = comp_res.json()["id"]

    app1_res = client.post(
        f"/api/v1/tasks/{task_id}/applications",
        headers={"Authorization": f"Bearer {prov1_token}"},
        json={"proposed_price": 1750, "message": "Приеду сегодня вечером со своим инструментом."},
    )
    assert app1_res.status_code == 201
    app1_id = app1_res.json()["id"]

    app2_res = client.post(
        f"/api/v1/tasks/{task_id}/applications",
        headers={"Authorization": f"Bearer {prov2_token}"},
        json={
            "company_id": company_id,
            "proposed_price": 2100,
            "message": "Гарантия на работы 12 месяцев.",
        },
    )
    assert app2_res.status_code == 201
    app2_id = app2_res.json()["id"]

    # Visibility scoping: owner sees 2 applications, prov1 sees only 1
    owner_apps = client.get(
        f"/api/v1/tasks/{task_id}/applications",
        headers={"Authorization": f"Bearer {cust_token}"},
    )
    assert owner_apps.status_code == 200
    assert len(owner_apps.json()) == 2

    prov1_apps = client.get(
        f"/api/v1/tasks/{task_id}/applications",
        headers={"Authorization": f"Bearer {prov1_token}"},
    )
    assert prov1_apps.status_code == 200
    assert len(prov1_apps.json()) == 1
    assert prov1_apps.json()[0]["id"] == app1_id

    # 3. Non-owner cannot accept application
    assert (
        client.post(
            f"/api/v1/applications/{app1_id}/accept",
            headers={"Authorization": f"Bearer {prov1_token}"},
        ).status_code
        == 403
    )

    # 4. Atomic accept by task owner
    accept_res = client.post(
        f"/api/v1/applications/{app1_id}/accept",
        headers={"Authorization": f"Bearer {cust_token}"},
    )
    assert accept_res.status_code == 200
    accept_data = accept_res.json()
    assert accept_data["application"]["status"] == "ACCEPTED"
    order_id = accept_data["order"]["id"]
    assert accept_data["order"]["status"] == "CONFIRMED"
    assert accept_data["order"]["price"] == 1750
    assert accept_data["order"]["provider_user_id"] == prov1_id

    # Verify task is ASSIGNED and other application is REJECTED
    assert client.get(f"/api/v1/tasks/{task_id}").json()["status"] == "ASSIGNED"
    all_apps_after = client.get(
        f"/api/v1/tasks/{task_id}/applications",
        headers={"Authorization": f"Bearer {cust_token}"},
    ).json()
    statuses_by_id = {a["id"]: a["status"] for a in all_apps_after}
    assert statuses_by_id[app1_id] == "ACCEPTED"
    assert statuses_by_id[app2_id] == "REJECTED"

    # Second accept must fail with 409
    assert (
        client.post(
            f"/api/v1/applications/{app2_id}/accept",
            headers={"Authorization": f"Bearer {cust_token}"},
        ).status_code
        == 409
    )

    # 5. Order state machine transitions
    # Outsider cannot view order
    assert (
        client.get(
            f"/api/v1/orders/{order_id}",
            headers={"Authorization": f"Bearer {outsider_token}"},
        ).status_code
        == 403
    )

    # Customer cannot move CONFIRMED -> IN_PROGRESS
    assert (
        client.patch(
            f"/api/v1/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {cust_token}"},
            json={"status": "IN_PROGRESS"},
        ).status_code
        == 403
    )

    # Provider moves CONFIRMED -> IN_PROGRESS
    in_prog = client.patch(
        f"/api/v1/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {prov1_token}"},
        json={"status": "IN_PROGRESS"},
    )
    assert in_prog.status_code == 200
    assert in_prog.json()["status"] == "IN_PROGRESS"

    # Cannot leave review before COMPLETED
    early_rev = client.post(
        "/api/v1/reviews",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={"order_id": order_id, "rating": 5, "comment": "Рано"},
    )
    assert early_rev.status_code == 409

    # Provider cannot move IN_PROGRESS -> COMPLETED (only customer confirms)
    assert (
        client.patch(
            f"/api/v1/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {prov1_token}"},
            json={"status": "COMPLETED"},
        ).status_code
        == 403
    )

    assert (
        client.patch(
            f"/api/v1/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {cust_token}"},
            json={"status": "COMPLETED"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/orders/{order_id}/submit-work",
            headers={"Authorization": f"Bearer {prov1_token}"},
        ).status_code
        == 200
    )
    # Customer confirms completion IN_PROGRESS -> COMPLETED
    completed = client.patch(
        f"/api/v1/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={"status": "COMPLETED"},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"
    assert client.get(f"/api/v1/tasks/{task_id}").json()["status"] == "COMPLETED"

    # Terminal status cannot transition further
    assert (
        client.patch(
            f"/api/v1/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {cust_token}"},
            json={"status": "CANCELLED"},
        ).status_code
        == 409
    )

    # 6. Reviews & atomic rating recalculation
    # Outsider cannot review
    assert (
        client.post(
            "/api/v1/reviews",
            headers={"Authorization": f"Bearer {outsider_token}"},
            json={"order_id": order_id, "rating": 1, "comment": "Чужой отзыв"},
        ).status_code
        == 403
    )

    rev_res = client.post(
        "/api/v1/reviews",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={"order_id": order_id, "rating": 5, "comment": "Отличная работа!"},
    )
    assert rev_res.status_code == 201
    assert rev_res.json()["target_user_id"] == prov1_id

    # Duplicate review by same author is rejected
    dup_rev = client.post(
        "/api/v1/reviews",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={"order_id": order_id, "rating": 4, "comment": "Дубль"},
    )
    assert dup_rev.status_code == 409
    assert dup_rev.json()["code"] == "REVIEW_ALREADY_EXISTS"

    # Provider's public profile rating is atomically updated
    prov_pub = client.get(f"/api/v1/users/{prov1_id}").json()
    assert prov_pub["rating"] == 5.0
    assert prov_pub["reviews_count"] == 1

    # Public reviews list returns the review
    revs_list = client.get("/api/v1/reviews", params={"target_user_id": prov1_id}).json()
    assert len(revs_list) == 1
    assert revs_list[0]["author_id"] == cust_id


def test_direct_order_dispute_resolution_and_reports_moderation(
    client: TestClient, db_session: Session
) -> None:
    cat = Category(slug="cleaning", name="Клининг")
    db_session.add(cat)
    db_session.commit()
    db_session.refresh(cat)

    admin_token = _create_admin_and_login(client, db_session)
    prov_token, _ = _register(client, "cleaner@exser.local", "Клинер Елена")
    cust_token, _ = _register(client, "client@exser.local", "Клиент Иван")

    svc_res = client.post(
        "/api/v1/services",
        headers={"Authorization": f"Bearer {prov_token}"},
        json={
            "category_id": cat.id,
            "title": "Экспресс-уборка",
            "description": "Быстрая поддерживающая уборка квартиры за 2 часа.",
            "price_min": 2500,
            "district": "Западный",
        },
    )
    assert svc_res.status_code == 201
    svc_id = svc_res.json()["id"]

    # Direct order -> CREATED
    order_res = client.post(
        "/api/v1/orders",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={"service_id": svc_id, "comment": "Прошу приехать в 14:00"},
    )
    assert order_res.status_code == 201
    order_id = order_res.json()["id"]
    assert order_res.json()["status"] == "CREATED"

    # Provider confirms -> starts -> customer opens dispute
    assert (
        client.patch(
            f"/api/v1/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {prov_token}"},
            json={"status": "CONFIRMED"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {prov_token}"},
            json={"status": "IN_PROGRESS"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {cust_token}"},
            json={"status": "DISPUTED"},
        ).status_code
        == 200
    )

    # Regular user cannot resolve DISPUTED order
    assert (
        client.patch(
            f"/api/v1/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {cust_token}"},
            json={"status": "CANCELLED"},
        ).status_code
        == 403
    )

    # Admin resolves DISPUTED -> CANCELLED
    resolved = client.patch(
        f"/api/v1/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "CANCELLED"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "CANCELLED"

    # Reports workflow
    rep_res = client.post(
        "/api/v1/reports",
        headers={"Authorization": f"Bearer {cust_token}"},
        json={
            "target_type": "SERVICE",
            "target_id": svc_id,
            "reason": "Некорректная цена в описании услуги",
        },
    )
    assert rep_res.status_code == 201
    rep_id = rep_res.json()["id"]

    # Non-admin cannot view or update reports
    assert (
        client.get("/api/v1/reports", headers={"Authorization": f"Bearer {cust_token}"}).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/reports/{rep_id}",
            headers={"Authorization": f"Bearer {cust_token}"},
            json={"status": "RESOLVED"},
        ).status_code
        == 403
    )

    # Admin lists and updates report
    admin_list = client.get("/api/v1/reports", headers={"Authorization": f"Bearer {admin_token}"})
    assert admin_list.status_code == 200
    assert len(admin_list.json()) == 1

    admin_patch = client.patch(
        f"/api/v1/reports/{rep_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "RESOLVED"},
    )
    assert admin_patch.status_code == 200
    assert admin_patch.json()["status"] == "RESOLVED"
