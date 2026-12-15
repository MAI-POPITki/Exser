from datetime import UTC, datetime
from hashlib import sha256

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.modules.auth.schemas import (
    AuthResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)
from app.modules.marketplace.models import RefreshSession
from app.modules.users.models import Profile, User, UserRole
from app.modules.users.schemas import UserMeResponse


def digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def issue(db: Session, user_id: int) -> str:
    token = create_refresh_token(user_id)
    expiry = decode_token(token, "refresh")["exp"]
    db.execute(delete(RefreshSession).where(RefreshSession.expires_at <= datetime.now(UTC)))
    db.add(
        RefreshSession(
            digest=digest(token), user_id=user_id, expires_at=datetime.fromtimestamp(expiry, UTC)
        )
    )
    db.commit()
    return token


def revoke(db: Session, token: str) -> bool:
    return (
        db.scalar(
            delete(RefreshSession)
            .where(RefreshSession.digest == digest(token))
            .returning(RefreshSession.user_id)
        )
        is not None
    )


def register_user(db: Session, payload: RegisterRequest) -> AuthResponse:
    normalized_email = payload.email.strip().lower()
    if get_settings().PRODUCTION and normalized_email.endswith("@exser.local"):
        raise UnauthorizedError("Демоаккаунты отключены")
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise ConflictError(
            "Пользователь с таким email уже зарегистрирован",
            code="EMAIL_ALREADY_EXISTS",
        )

    user = User(
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        role=UserRole.USER,
        is_active=True,
        is_verified=False,
    )
    profile = Profile(
        user=user,
        full_name=payload.full_name.strip(),
        district=payload.district.strip() if payload.district else None,
        is_provider=payload.is_provider,
        is_available=True,
        skills=[],
    )
    db.add(user)
    db.add(profile)
    db.commit()
    db.refresh(user)
    db.refresh(profile)

    return AuthResponse(
        access_token=create_access_token(user.id, user.role),
        refresh_token=issue(db, user.id),
        user=UserMeResponse.model_validate(user),
    )


def login_user(db: Session, payload: LoginRequest) -> AuthResponse:
    normalized_email = payload.email.strip().lower()
    if get_settings().PRODUCTION and normalized_email.endswith("@exser.local"):
        raise UnauthorizedError("Демоаккаунты отключены")
    stmt = select(User).options(joinedload(User.profile)).where(User.email == normalized_email)
    user = db.scalar(stmt)

    if user is None or not verify_password(payload.password, user.hashed_password):
        raise UnauthorizedError("Неверный email или пароль", code="INVALID_CREDENTIALS")
    if not user.is_active:
        raise UnauthorizedError("Аккаунт деактивирован", code="USER_INACTIVE")

    return AuthResponse(
        access_token=create_access_token(user.id, user.role),
        refresh_token=issue(db, user.id),
        user=UserMeResponse.model_validate(user),
    )


def refresh_tokens(db: Session, payload: RefreshRequest) -> TokenResponse:
    token_data = decode_token(payload.refresh_token, expected_type="refresh")
    try:
        user_id = int(token_data["sub"])
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Недействительный refresh-токен", code="INVALID_TOKEN") from exc

    if not revoke(db, payload.refresh_token):
        raise UnauthorizedError("Сессия завершена")
    user = db.scalar(select(User).where(User.id == user_id))
    if (
        not user
        or not user.is_active
        or (get_settings().PRODUCTION and user.email.endswith("@exser.local"))
    ):
        raise UnauthorizedError("Пользователь не найден или деактивирован", code="USER_INACTIVE")

    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        refresh_token=issue(db, user.id),
    )
