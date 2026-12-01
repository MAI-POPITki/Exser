from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.categories.models import Category


def test_health_check(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


def test_register_login_refresh_and_me_flow(client: TestClient) -> None:
    # 1. Register
    register_payload = {
        "email": "Alice@Example.com",
        "password": "Password123!",
        "full_name": "Алиса Смирнова",
        "district": "Центральный",
        "is_provider": True,
    }
    reg_res = client.post("/api/v1/auth/register", json=register_payload)
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["token_type"] == "bearer"
    assert reg_data["access_token"]
    assert reg_data["refresh_token"]
    assert reg_data["user"]["email"] == "alice@example.com"
    assert reg_data["user"]["role"] == "USER"
    assert reg_data["user"]["profile"]["full_name"] == "Алиса Смирнова"
    assert reg_data["user"]["profile"]["is_provider"] is True

    # 2. Duplicate registration returns 409 with unified error format
    dup_res = client.post("/api/v1/auth/register", json=register_payload)
    assert dup_res.status_code == 409
    assert dup_res.json()["code"] == "EMAIL_ALREADY_EXISTS"
    assert "detail" in dup_res.json()

    # 3. Login with valid credentials
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "Password123!"},
    )
    assert login_res.status_code == 200
    tokens = login_res.json()

    # 4. Login with wrong password fails
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["code"] == "INVALID_CREDENTIALS"

    # 5. Protected route rejects unauthenticated access
    unauth_res = client.get("/api/v1/users/me")
    assert unauth_res.status_code == 401
    assert unauth_res.json()["code"] == "AUTH_REQUIRED"

    # 6. Protected route works with access token
    me_res = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "alice@example.com"

    # 7. Refresh token issues new pair
    refresh_res = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_res.status_code == 200
    new_tokens = refresh_res.json()
    assert new_tokens["access_token"]
    assert new_tokens["refresh_token"]

    # 8. Access token cannot be used as refresh token
    bad_refresh = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["access_token"]},
    )
    assert bad_refresh.status_code == 401
    assert bad_refresh.json()["code"] == "INVALID_TOKEN_TYPE"


def test_cannot_assign_admin_role_via_api(client: TestClient) -> None:
    # Attempting to pass role=ADMIN during registration is rejected
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@example.com",
            "password": "Password123!",
            "full_name": "Attacker",
            "role": "ADMIN",
        },
    )
    assert reg_res.status_code == 422
    assert reg_res.json()["code"] == "VALIDATION_ERROR"

    # Register normally, then attempt to escalate role via PATCH /users/me
    ok_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "user@example.com",
            "password": "Password123!",
            "full_name": "Regular User",
        },
    )
    assert ok_reg.status_code == 201
    token = ok_reg.json()["access_token"]

    patch_res = client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"full_name": "Updated", "role": "ADMIN"},
    )
    assert patch_res.status_code == 422
    assert patch_res.json()["code"] == "VALIDATION_ERROR"


def test_profile_update_and_public_privacy(client: TestClient) -> None:
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "private@example.com",
            "password": "Password123!",
            "full_name": "Иван Петров",
        },
    )
    assert reg_res.status_code == 201
    token = reg_res.json()["access_token"]
    user_id = reg_res.json()["user"]["id"]

    patch_res = client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "bio": "Опытный мастер по мелкому ремонту",
            "district": "Северный",
            "skills": ["сантехника", "электрика"],
            "phone": "+79990001122",
            "is_provider": True,
            "latitude": 55.7558,
            "longitude": 37.6173,
        },
    )
    assert patch_res.status_code == 200
    me_data = patch_res.json()
    assert me_data["profile"]["phone"] == "+79990001122"
    assert me_data["profile"]["skills"] == ["сантехника", "электрика"]

    # Public profile must NOT expose email or phone
    public_res = client.get(f"/api/v1/users/{user_id}")
    assert public_res.status_code == 200
    public_data = public_res.json()
    assert public_data["full_name"] == "Иван Петров"
    assert public_data["district"] == "Северный"
    assert public_data["skills"] == ["сантехника", "электрика"]
    assert "email" not in public_data
    assert "phone" not in public_data


def test_list_categories(client: TestClient, db_session: Session) -> None:
    db_session.add_all(
        [
            Category(slug="plumbing", name="Сантехника", description="Ремонт труб и кранов"),
            Category(slug="cleaning", name="Клининг", description="Уборка квартир"),
        ]
    )
    db_session.commit()

    response = client.get("/api/v1/categories")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert data[0]["slug"] == "plumbing"
    assert data[1]["name"] == "Клининг"
