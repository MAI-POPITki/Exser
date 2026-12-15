# База данных Exser (PostgreSQL 16 + SQLAlchemy 2.0)

Все основные таблицы используют целочисленный `id` (`autoincrement`) и временные метки `created_at` / `updated_at` в UTC (`TIMESTAMP WITH TIME ZONE`). Миграции управляются через Alembic (`backend/alembic/versions/`).

## Таблицы P0

Миграция `0004_chat` добавляет приватные диалоги:

- `chats`: `customer_id` и `provider_id` → `users`, заголовок и одна исходная ссылка
  (`service_id`, `order_id` или `application_id`). Участники различны; диалог уникален для
  пары «услуга + заказчик», заказа или отклика. При удалении источника ссылка становится
  `NULL`, заголовок и сообщения сохраняются. Удаление участника удаляет его диалоги.
- `chat_messages`: `chat_id` → `chats`, `sender_id` → `users`, текст длиной 1–4000 символов
  и `created_at`. Составной индекс `(chat_id, id)` обслуживает историю и обновления
  по курсору. Автор сообщения определяется авторизацией, доступ проверяется по участникам.

| Таблица | Назначение | Ключевые поля и связи |
|---|---|---|
| `users` | Аккаунты пользователей | `email` (unique, index), `hashed_password` (bcrypt), `role` (`USER` / `ADMIN`), `is_active`, `is_verified` |
| `profiles` | Профили пользователей (1:1 с `users`) | `user_id` (unique FK → `users.id`), `full_name`, `bio`, `district`, `skills` (`JSONB`), `phone` (приватное поле), `is_provider`, `is_available`, `rating`, `reviews_count`, `latitude`, `longitude` |
| `companies` | Сервисные компании | `owner_id` (FK → `users.id`), `name`, `description`, `district`, `inn_or_requisites`, `is_verified`, `rating`, `reviews_count` |
| `categories` | Справочник категорий | `slug` (unique, index), `name` (unique), `description` |
| `services` | Услуги исполнителей и компаний | `category_id` (FK), `provider_user_id` (FK, nullable), `company_id` (FK, nullable), `title`, `description`, `price_min`, `price_max`, `duration_minutes`, `district`, `latitude`, `longitude`, `is_available` |
| `tasks` | Задания заказчиков | `customer_id` (FK), `category_id` (FK), `title`, `description`, `budget`, `district`, `scheduled_date`, `status` (`OPEN`, `ASSIGNED`, `COMPLETED`, `CANCELLED`) |
| `applications` | Отклики на задания | `task_id` (FK), `applicant_user_id` (FK, nullable), `company_id` (FK, nullable), `proposed_price`, `message`, `status` (`PENDING`, `ACCEPTED`, `REJECTED`) |
| `orders` | Заказы (прямые и по заданиям) | `customer_id` (FK), `provider_user_id` (FK, nullable), `company_id` (FK, nullable), `service_id` (FK, nullable), `task_id` (FK, nullable), `title`, `description`, `price`, `scheduled_at`, `status` |
| `reviews` | Отзывы по завершённым заказам | `order_id` (FK), `author_id` (FK), `target_user_id` (FK, nullable), `target_company_id` (FK, nullable), `rating` (1..5), `comment` |
| `reports` | Жалобы для модерации | `reporter_id` (FK), `target_type` (`USER`, `COMPANY`, `SERVICE`, `TASK`), `target_id`, `reason`, `status` (`OPEN`, `REVIEWED`, `RESOLVED`, `DISMISSED`) |

## Критические инварианты

1. **XOR владельца (PostgreSQL `CheckConstraint`):**
   - `services` (`ck_services_owner_xor`): заполнено строго одно поле — `provider_user_id` или `company_id`.
   - `applications` (`ck_applications_applicant_xor`): строго одно — `applicant_user_id` или `company_id`.
   - `orders` (`ck_orders_provider_xor`): строго одно — `provider_user_id` или `company_id`.
   - `reviews` (`ck_reviews_target_xor`): строго одно — `target_user_id` или `target_company_id`.
2. **Уникальность отзыва:** `UNIQUE(order_id, author_id)` (`uq_reviews_order_author`) + проверка `rating BETWEEN 1 AND 5`.
3. **Атомарное принятие отклика:** выполняется в одной транзакции с блокировкой строки задания (`SELECT ... FOR UPDATE`) — выбранный отклик → `ACCEPTED`, остальные → `REJECTED`, задание → `ASSIGNED`, создаётся `Order(status=CONFIRMED)`.
4. **Атомарный пересчёт рейтинга:** при создании отзыва в той же транзакции пересчитываются `rating` и `reviews_count` у целевого `Profile` или `Company`.
5. **Приватность и защита от IDOR:** поля `email` и `phone` не включаются в публичные DTO; роль `ADMIN` не может быть задана через API регистрации или обновления профиля.

## Дополнения 0005–0009

- 0005 и 0006 добавили фотографии, состояние прочтения, избранное и availability_slots. Уникальный индекс uq_orders_active_slot исключает повторную бронь одного слота для неотменённых заказов.
- 0007 и 0008 добавили данные сдачи, разбор споров, сообщения с фото и одноразовые приглашения модераторов.
- [0009](../backend/alembic/versions/0009_planning.py) добавляет company_staff с составным ключом компании и пользователя, refresh_sessions с хешами токенов, service_vectors с версией модели и сериализованным вектором. Для сравнения векторов требуется расширение vector. Без него таблица может оставаться пустой.
- Слот может относиться к компании и конкретной услуге. Скидка и срок действия хранятся в слоте. В orders фиксируются base_price, discount_pct, итоговая price и assigned_id. plan_key объединяет заказы одного подтверждения SmartDay у заказчика. batch_key обозначает пару Together. visit_lat и visit_lon используются для подбора при согласии.
- Уникальный индекс uq_one_order_per_task не допускает двух заказов с одинаковым ненулевым task_id. Перед обновлением проверьте дубли по инструкции в [отчёте](KIR.md).
