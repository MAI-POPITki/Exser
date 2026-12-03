from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.modules.disputes.models import ModeratorInvite
from app.modules.users.models import Profile, User, UserRole


def test_moderator_code_is_bound_to_login_and_cannot_be_reused(
    client: TestClient,
    db_session: Session,
) -> None:
    def account(email: str, role: UserRole = UserRole.USER) -> tuple[User, dict[str, str]]:
        user = User(
            email=email,
            hashed_password="unused",
            role=role,
            profile=Profile(full_name="Reviewer"),
        )
        db_session.add(user)
        db_session.commit()
        return user, {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}

    user, owner = account("owner@example.test")
    _, other = account("other@example.test")
    _, demo = account("admin@exser.local", UserRole.ADMIN)
    code, expired = token_urlsafe(32), token_urlsafe(32)
    now = datetime.now(UTC)
    for value, expiration in [
        (code, now + timedelta(hours=1)),
        (expired, now - timedelta(seconds=1)),
    ]:
        db_session.add(
            ModeratorInvite(digest=sha256(value.encode()).hexdigest(), expires_at=expiration)
        )
    db_session.commit()

    endpoint = "/api/v1/disputes/activate-moderator"
    assert client.post(endpoint, json={"code": code}).status_code == 401
    assert client.post(endpoint, headers=demo, json={"code": code}).status_code == 403
    assert client.post(endpoint, headers=owner, json={"code": expired}).status_code == 400
    assert client.post(endpoint, headers=owner, json={"code": token_urlsafe(32)}).status_code == 400
    assert client.get("/api/v1/disputes", headers=owner).status_code == 403
    assert client.post(endpoint, headers=owner, json={"code": code}).status_code == 204
    assert client.get("/api/v1/disputes", headers=owner).status_code == 200
    assert client.post(endpoint, headers=other, json={"code": code}).status_code == 409
    assert client.get("/api/v1/disputes", headers=other).status_code == 403
    assert client.get("/api/v1/users/me", headers=owner).json()["role"] == "USER"
    user.can_moderate_disputes = False
    db_session.commit()
    assert client.post(endpoint, headers=owner, json={"code": code}).status_code == 409
