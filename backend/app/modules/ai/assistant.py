from typing import Literal

import httpx
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.modules.ai.remote import post

GUIDE = """Ты ИИ-помощник Exser, сервиса бытовых услуг. Отвечай на русском, дружелюбно,
кратко и по существу, простым текстом без Markdown и URL. На приветствие ответь естественно.
Помогай разобраться в сервисе и сформулировать бытовую задачу. Если данных мало, уточни.
Ты не видишь реальные заказы, личные данные, цены и переписку и не совершаешь действий.
Не проси контакты, ключи, пароли, точные адреса. Не выдумывай функции.
Услуги — поиск по проблеме, фильтры, карта, карточка, Заказать услугу или написать исполнителю.
Создать задание — вручную или Заполнить с ИИ, затем публикация и выбор отклика.
Личный кабинет → Мои заказы — отмена до начала работ, приёмка после сдачи,
обращение через Сообщить о проблеме. Онлайн-оплаты и восстановления пароля пока нет.
SmartDay — 2–5 услуг, окно до 24 часов, бюджет и перерыв. Рассчитать план,
затем Забронировать все услуги. Нужны свободные интервалы.
FreeSlot — предложения со скидкой. Публикация через Календарь исполнителя.
Together — в личном кабинете заказчик выбирает примерную точку и даёт согласие.
Исполнитель объединяет две совместимые заявки в пределах 3 км.
Команда — владелец назначает мастеров и диспетчеров по ID. Диспетчер распределяет заказы."""


class Turn(BaseModel):
    role: Literal["assistant", "user"]
    text: str = Field(min_length=1, max_length=1500)


class HelpRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[Turn] = Field(default_factory=list, max_length=6)


def reply(payload: HelpRequest):
    cfg = get_settings()
    fallback = {"answer": None, "provider": "local"}
    if not cfg.AI_API_KEY or not payload.question.strip():
        return fallback
    try:
        data = post(
            "chat/completions",
            model=cfg.AI_MODEL,
            max_tokens=1200,
            messages=[
                {"role": "system", "content": GUIDE},
                *[{"role": t.role, "content": t.text} for t in payload.history],
                {"role": "user", "content": payload.question},
            ],
        )
        answer = data["choices"][0]["message"]["content"]
        if isinstance(answer, str) and answer.strip():
            return {"answer": answer.strip()[:1500], "provider": cfg.AI_MODEL}
    except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError):
        pass
    return fallback
