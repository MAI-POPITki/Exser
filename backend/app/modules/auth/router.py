from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.limits import rate_limit
from app.modules.auth import service
from app.modules.auth.schemas import (
    AuthResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)

router = APIRouter(prefix="/auth", tags=["Auth"], dependencies=[Depends(rate_limit)])
PATH = get_settings().API_V1_PREFIX + "/auth"


def browser(request: Request):
    origin = request.headers.get("origin")
    if (
        origin
        and origin not in get_settings().cors_origins_list
        and origin != str(request.base_url).rstrip("/")
    ):
        raise ForbiddenError()
    return request.headers.get("x-exser-client") == "web"


def deliver(data: TokenResponse, response: Response, web: bool):
    response.headers["Cache-Control"] = "no-store"
    if web:
        config = get_settings()
        response.set_cookie(
            "exser_refresh",
            data.refresh_token,
            path=PATH,
            httponly=True,
            samesite="none" if config.PRODUCTION else "lax",
            secure=config.PRODUCTION,
            max_age=config.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        )
        data.refresh_token = ""
    return data


@router.post("/register", response_model=AuthResponse, status_code=201)
def register(
    payload: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)
):
    web = browser(request)
    return deliver(service.register_user(db, payload), response, web)


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)
):
    web = browser(request)
    return deliver(service.login_user(db, payload), response, web)


def token(request, web, payload):
    if not web and payload:
        return payload
    if web and request.cookies.get("exser_refresh"):
        return RefreshRequest(refresh_token=request.cookies["exser_refresh"])
    raise UnauthorizedError()


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    db: Session = Depends(get_db),
):
    web = browser(request)
    return deliver(service.refresh_tokens(db, token(request, web, payload)), response, web)


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    db: Session = Depends(get_db),
):
    web = browser(request)
    service.revoke(db, token(request, web, payload).refresh_token)
    db.commit()
    if web:
        response.delete_cookie(
            "exser_refresh",
            path=PATH,
            secure=get_settings().PRODUCTION,
            samesite="none" if get_settings().PRODUCTION else "lax",
        )
