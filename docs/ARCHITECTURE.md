# Архитектура Exser (P0)

## 1. Модульный монолит

Backend построен как модульный монолит на FastAPI с прагматичной слоистостью внутри каждого доменного модуля (`backend/app/modules/<module>/`):

- `router.py` — HTTP-маршруты, валидация запросов/ответов, внедрение зависимостей (`get_db`, `get_current_user`, `require_admin`). Бизнес-логика в роутерах отсутствует.
- `service.py` — бизнес-логика, проверка прав доступа (IDOR), транзакции и переходы состояний.
- `repository.py` — выделяется там, где SQL-запросы сложные (например, `services/repository.py` для полнотекстового поиска и многофакторной фильтрации).
- `models.py` / `schemas.py` — синхронные SQLAlchemy 2.0 ORM-модели и Pydantic v2 DTO.

Все ошибки API унифицированы в `app/core/exceptions.py`:
```json
{
  "detail": "Человекочитаемое описание ошибки",
  "code": "MACHINE_READABLE_ERROR_CODE"
}
```

## 2. Потоки ключевых сценариев

```mermaid
flowchart LR
    U["Пользователь (Browser / React SPA)"] -->|"HTTP JSON + Bearer JWT"| API["FastAPI /api/v1"]
    API -->|"Сценарий 1: Поиск и прямой заказ"| SVC["modules/services + modules/orders"]
    API -->|"Сценарий 2: Задание + ИИ-черновик"| TASK["modules/ai + modules/tasks"]
    TASK -->|"Отклики + Атомарный accept"| APP["modules/applications -> Order(CONFIRMED)"]
    SVC --> DB[("PostgreSQL 16")]
    APP --> DB
```

## 3. Машина состояний заказа (`PATCH /api/v1/orders/{id}/status`)

```mermaid
stateDiagram-v2
    [*] --> CREATED : Прямой заказ услуги
    [*] --> CONFIRMED : Атомарное принятие отклика
    CREATED --> CONFIRMED : Исполнитель / Владелец компании
    CREATED --> CANCELLED : Заказчик или Исполнитель
    CONFIRMED --> IN_PROGRESS : Исполнитель / Владелец компании
    CONFIRMED --> CANCELLED : Заказчик или Исполнитель
    IN_PROGRESS --> COMPLETED : Заказчик (подтверждение)
    IN_PROGRESS --> DISPUTED : Заказчик или Исполнитель
    DISPUTED --> COMPLETED : ADMIN
    DISPUTED --> CANCELLED : ADMIN
    COMPLETED --> [*]
    CANCELLED --> [*]
```

- `COMPLETED` и `CANCELLED` являются терминальными статусами.
- Недопустимый переход возвращает `409 Conflict` (`INVALID_STATUS_TRANSITION`).
- Попытка перехода неавторизованной ролью возвращает `403 Forbidden` (`FORBIDDEN_TRANSITION`).

## 4. Приватная переписка

`modules/chat/` предоставляет `POST /api/v1/chats`, список диалогов, просмотр диалога и
`GET/POST /api/v1/chats/{id}/messages`. Контекст создания — ровно один `service_id`,
`order_id` или `application_id`; участников определяет сервер. У услуги заказчиком
становится инициатор, у заказа/отклика берутся существующие участники. Компанию представляет
её владелец на момент создания диалога. Состав участников уже созданного диалога фиксирован.
Администратор без участия в диалоге не получает доступ к переписке.

Уникальные ограничения предотвращают дубли диалогов, включая одновременное открытие.
Сообщения упорядочены по ID; загрузка поддерживает `before_id`, `after_id` и ограниченный
`limit`. Блокировка строки диалога при отправке сохраняет порядок фиксации сообщений для
курсора. React получает новые сообщения последовательными запросами каждые 3 секунды,
объединяет их по ID и отменяет запросы при смене диалога. WebSocket и внешние сервисы
не требуются. Миграция `0004_chat` добавляет `chats` и `chat_messages`; удаление исходной
услуги/заказа/отклика обнуляет ссылку, сохраняя заголовок и историю переписки.

## 5. Точки расширения для P1 / P2

| Модуль | Интерфейс (ABC) | Реализация P0 | План развития P1/P2 |
|---|---|---|---|
| `modules/ai/` | `AIProvider` (`generate_task_draft`, `moderate_text`) | `MockAIProvider` (детерминированный разбор по ключевым словам) | Подключение внешнего LLM API (структурирование заданий, анализ фото, модерация) |
| `modules/payments/` | `PaymentProvider` (`create_payment`, `get_status`, `cancel_payment`, `refund_payment`, `confirm_deal`) | `MockPaymentProvider` (in-memory статусы, без хранения карт) | Интеграция безопасной сделки через ЮKassa |
| `modules/logistics/` | `OrderGrouper` (`group_orders`) | `HaversineOrderGrouper` (радиус по формуле Хаверсина + временное окно) | Оптимизация маршрутов и пакетных заказов через Google OR-Tools |
