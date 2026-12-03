from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.media.photos import PhotoInput


class ChatCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_id: int | None = Field(default=None, ge=1)
    order_id: int | None = Field(default=None, ge=1)
    application_id: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def single_context(self) -> "ChatCreateRequest":
        if sum(v is not None for v in (self.service_id, self.order_id, self.application_id)) != 1:
            raise ValueError("Укажите одну услугу, заказ или отклик")
        return self


class MessageCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(default="", max_length=4000)
    photo: PhotoInput | None = None

    @model_validator(mode="after")
    def require_content(self) -> "MessageCreateRequest":
        if not self.body and self.photo is None:
            raise ValueError("Добавьте текст или фото")
        return self

    @field_validator("body", mode="before")
    @classmethod
    def trim_body(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    chat_id: int
    sender_id: int
    body: str
    created_at: datetime
    has_photo: bool = False


class ChatPeer(BaseModel):
    id: int
    name: str


class ChatResponse(BaseModel):
    id: int
    title: str
    peer: ChatPeer
    service_id: int | None
    order_id: int | None
    application_id: int | None
    last_message: MessageResponse | None
    updated_at: datetime
    unread_count: int = 0


class UnreadResponse(BaseModel):
    unread_count: int


class ChatReadRequest(BaseModel):
    message_id: int = Field(ge=1)


class ChatListResponse(BaseModel):
    items: list[ChatResponse]
    total: int
    page: int
    page_size: int
    pages: int


class MessageListResponse(BaseModel):
    items: list[MessageResponse]
    has_more: bool
