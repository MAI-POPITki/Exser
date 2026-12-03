from datetime import UTC, datetime
from math import ceil

from sqlalchemy import case, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.orm.attributes import flag_modified

from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.modules.applications.models import Application
from app.modules.chat.models import Chat, Message
from app.modules.chat.schemas import (
    ChatCreateRequest,
    ChatListResponse,
    ChatPeer,
    ChatResponse,
    MessageCreateRequest,
    MessageListResponse,
    MessageResponse,
)
from app.modules.media.photos import prepare_photo
from app.modules.orders.models import Order
from app.modules.services.models import Service
from app.modules.users.models import User


def require_participant(chat: Chat, user: User) -> None:
    if user.id not in (chat.customer_id, chat.provider_id):
        raise ForbiddenError("Переписка доступна только её участникам")


def load_chat(db: Session, chat_id: int, user: User, *, lock: bool = False) -> Chat:
    stmt = select(Chat).where(Chat.id == chat_id)
    if lock:
        stmt = stmt.with_for_update()
    chat = db.scalar(stmt)
    if chat is None:
        raise NotFoundError("Диалог не найден", code="CHAT_NOT_FOUND")
    require_participant(chat, user)
    return chat


def _visible_to(user: User):
    return or_(Chat.customer_id == user.id, Chat.provider_id == user.id)


def _unread_messages(user: User):
    read_id = case(
        (Chat.customer_id == user.id, Chat.customer_last_read_id),
        else_=Chat.provider_last_read_id,
    )
    return select(func.count(Message.id)).where(
        Message.chat_id == Chat.id, Message.id > read_id, Message.sender_id != user.id
    )


def unread_count(db: Session, user: User) -> int:
    return (
        db.scalar(
            _unread_messages(user).join(Chat, Chat.id == Message.chat_id).where(_visible_to(user))
        )
        or 0
    )


def mark_read(db: Session, chat_id: int, user: User, message_id: int) -> None:
    chat = load_chat(db, chat_id, user, lock=True)
    if (
        db.scalar(select(Message.id).where(Message.chat_id == chat.id, Message.id == message_id))
        is None
    ):
        raise NotFoundError("Сообщение не найдено")
    # Keep read cursors monotonic, including when a second device reports an older ID.
    if chat.customer_id == user.id:
        chat.customer_last_read_id = max(chat.customer_last_read_id, message_id)
    else:
        chat.provider_last_read_id = max(chat.provider_last_read_id, message_id)
    # Reading does not change inbox order (TimestampMixin otherwise updates this column).
    flag_modified(chat, "updated_at")
    db.commit()


def _chat_query(user: User):
    latest_id = (
        select(Message.id)
        .where(Message.chat_id == Chat.id)
        .order_by(Message.id.desc())
        .limit(1)
        .correlate(Chat)
        .scalar_subquery()
    )
    return (
        select(Chat, Message, _unread_messages(user).correlate(Chat).scalar_subquery())
        .outerjoin(Message, Message.id == latest_id)
        .options(
            joinedload(Chat.customer).joinedload(User.profile),
            joinedload(Chat.provider).joinedload(User.profile),
        )
    )


def _to_response(chat: Chat, message: Message | None, user: User, unread: int) -> ChatResponse:
    peer = chat.provider if chat.customer_id == user.id else chat.customer
    return ChatResponse(
        id=chat.id,
        title=chat.title,
        peer=ChatPeer(id=peer.id, name=peer.profile.full_name if peer.profile else "Пользователь"),
        service_id=chat.service_id,
        order_id=chat.order_id,
        application_id=chat.application_id,
        last_message=MessageResponse.model_validate(message) if message else None,
        updated_at=chat.updated_at,
        unread_count=unread,
    )


def get_chat(db: Session, chat_id: int, user: User) -> ChatResponse:
    row = db.execute(_chat_query(user).where(Chat.id == chat_id, _visible_to(user))).first()
    if row is None:
        load_chat(db, chat_id, user)
        raise NotFoundError("Диалог не найден", code="CHAT_NOT_FOUND")
    chat, message, unread = row
    return _to_response(chat, message, user, unread)


def open_chat(db: Session, payload: ChatCreateRequest, user: User) -> ChatResponse:
    if payload.service_id is not None:
        svc = db.scalar(select(Service).where(Service.id == payload.service_id))
        if svc is None:
            raise NotFoundError("Услуга не найдена", code="SERVICE_NOT_FOUND")
        customer_id = user.id
        provider_id = svc.provider_user_id if svc.company is None else svc.company.owner_id
        title = svc.title
        constraint = "uq_chats_service_customer"
        context_filter = (Chat.service_id == svc.id) & (Chat.customer_id == user.id)
    elif payload.order_id is not None:
        order = db.scalar(select(Order).where(Order.id == payload.order_id))
        if order is None:
            raise NotFoundError("Заказ не найден", code="ORDER_NOT_FOUND")
        customer_id = order.customer_id
        provider_id = order.provider_user_id if order.company is None else order.company.owner_id
        title = order.title
        constraint = "uq_chats_order"
        context_filter = Chat.order_id == order.id
    else:
        application = db.scalar(select(Application).where(Application.id == payload.application_id))
        if application is None:
            raise NotFoundError("Отклик не найден", code="APPLICATION_NOT_FOUND")
        customer_id = application.task.customer_id
        provider_id = (
            application.applicant_user_id
            if application.company is None
            else application.company.owner_id
        )
        title = application.task.title
        constraint = "uq_chats_application"
        context_filter = Chat.application_id == application.id

    if provider_id is None:
        raise BadRequestError("Исполнитель больше недоступен")
    if customer_id == provider_id:
        raise BadRequestError("Нельзя начать переписку с самим собой", code="CANNOT_CHAT_WITH_SELF")
    if user.id not in (customer_id, provider_id):
        raise ForbiddenError("Начать переписку могут только заказчик и исполнитель")

    # A unique constraint also prevents duplicates when both participants open at once.
    stmt = (
        insert(Chat)
        .values(
            customer_id=customer_id,
            provider_id=provider_id,
            title=title,
            **payload.model_dump(),
        )
        .on_conflict_do_nothing(constraint=constraint)
        .returning(Chat.id)
    )
    chat_id = db.scalar(stmt)
    if chat_id is None:
        chat_id = db.scalar(select(Chat.id).where(context_filter))
    db.commit()
    assert chat_id is not None
    return get_chat(db, chat_id, user)


def list_chats(db: Session, user: User, page: int, page_size: int) -> ChatListResponse:
    visible = _visible_to(user)
    total = db.scalar(select(func.count()).select_from(Chat).where(visible)) or 0
    rows = db.execute(
        _chat_query(user)
        .where(visible)
        .order_by(Chat.updated_at.desc(), Chat.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ChatListResponse(
        items=[_to_response(chat, message, user, unread) for chat, message, unread in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size),
    )


def list_messages(
    db: Session,
    chat_id: int,
    user: User,
    before_id: int | None,
    after_id: int | None,
    limit: int,
) -> MessageListResponse:
    load_chat(db, chat_id, user)
    if before_id is not None and after_id is not None:
        raise BadRequestError("Выберите одно направление загрузки сообщений")
    stmt = select(Message).where(Message.chat_id == chat_id)
    if before_id is not None:
        stmt = stmt.where(Message.id < before_id)
    if after_id is not None:
        stmt = stmt.where(Message.id > after_id).order_by(Message.id.asc())
    else:
        stmt = stmt.order_by(Message.id.desc())
    messages = list(db.scalars(stmt.limit(limit + 1)).all())
    has_more = len(messages) > limit
    messages = messages[:limit]
    if after_id is None:
        messages.reverse()
    return MessageListResponse(
        items=[MessageResponse.model_validate(message) for message in messages],
        has_more=has_more,
    )


def get_message_photo(db: Session, chat_id: int, message_id: int, user: User) -> bytes:
    load_chat(db, chat_id, user)
    data = db.scalar(
        select(Message.photo).where(Message.chat_id == chat_id, Message.id == message_id)
    )
    if data is None:
        raise NotFoundError("Фото не найдено")
    return data


def send_message(
    db: Session, chat_id: int, user: User, payload: MessageCreateRequest
) -> MessageResponse:
    # Serialize sends per conversation so message ID cursors follow commit order.
    chat = load_chat(db, chat_id, user, lock=True)
    photo = prepare_photo(payload.photo) if payload.photo is not None else None
    message = Message(chat_id=chat.id, sender_id=user.id, body=payload.body, photo=photo)
    db.add(message)
    chat.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(message)
    return MessageResponse.model_validate(message)
