from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.chat import service
from app.modules.chat.schemas import (
    ChatCreateRequest,
    ChatListResponse,
    ChatResponse,
    MessageCreateRequest,
    MessageListResponse,
    MessageResponse,
)
from app.modules.users.models import User

router = APIRouter(prefix="/chats", tags=["Chat"])


@router.post("", response_model=ChatResponse)
def open_chat(
    payload: ChatCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    return service.open_chat(db, payload, user)


@router.get("", response_model=ChatListResponse)
def list_chats(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatListResponse:
    return service.list_chats(db, user, page, page_size)


@router.get("/{chat_id}", response_model=ChatResponse)
def get_chat(
    chat_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    return service.get_chat(db, chat_id, user)


@router.get("/{chat_id}/messages", response_model=MessageListResponse)
def list_messages(
    chat_id: int,
    before_id: int | None = Query(default=None, ge=1),
    after_id: int | None = Query(default=None, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageListResponse:
    return service.list_messages(db, chat_id, user, before_id, after_id, limit)


@router.post(
    "/{chat_id}/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED
)
def send_message(
    chat_id: int,
    payload: MessageCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    return service.send_message(db, chat_id, user, payload.body)
