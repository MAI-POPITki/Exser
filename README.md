# Exser — гиперлокальная платформа бытовых услуг (P0)

**Exser** объединяет заказчиков, частных исполнителей и сервисные компании для решения бытовых задач рядом с домом (сантехника, клининг, выгул животных, курьерские поручения, ремонт техники, уход за растениями, компьютерная помощь, бытовые поручения).

## Ключевые сценарии P0

1. **Поиск и прямой заказ услуги:** поиск по тексту, фильтрация по категории, цене, рейтингу, району, типу исполнителя (частник / компания) и доступности, просмотр карточки и оформление прямого заказа.
2. **Публикация задания и отклики:** создание задания вручную или с помощью черновика от `MockAIProvider`, подача откликов частными специалистами и компаниями, атомарное принятие отклика с созданием подтверждённого заказа.
3. **Управление жизненным циклом заказа, отзывы и модерация:** строгая машина состояний заказа, отзывы по завершённым заказам с атомарным пересчётом рейтинга и базовая панель модерации жалоб для `ADMIN`.

## Технологический стек

| Слой | Технологии |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, `pydantic-settings`, синхронный SQLAlchemy 2.0, `psycopg[binary]`, Alembic |
| База данных | PostgreSQL 16 (`postgres:16-alpine`) |
| Авторизация | `PyJWT` (access + refresh JWT), `bcrypt` |
| Frontend | React 18, TypeScript (`strict`), Vite, Tailwind CSS, `react-router-dom` |
| Тестирование и качество | `pytest`, `httpx`, `ruff`, `vitest`, `tsc --noEmit` |
| Инфраструктура | Docker, Docker Compose, Makefile, GitHub Actions CI |

## Быстрый старт (Docker Compose)

1. Скопируйте переменные окружения (опционально — в `docker-compose.yml` заданы безопасные значения по умолчанию для локальной разработки):
   ```bash
   cp .env.example .env
   ```
2. Поднимите все сервисы одной командой:
   ```bash
   docker compose up --build
   ```
   Миграции Alembic применяются автоматически при старте контейнера `backend`.
3. Заполните базу демо-данными (скрипт идемпотентен):
   ```bash
   docker compose exec backend python -m scripts.seed
   ```

### Адреса сервисов
- **Frontend:** http://localhost:5173
- **Backend API:** http://localhost:8000/api/v1
- **Swagger UI:** http://localhost:8000/docs
- **Healthcheck:** http://localhost:8000/api/v1/health

## Тестовые аккаунты (после `seed.py`)

Пароль для всех демонстрационных аккаунтов: **`Password123!`**

| Email | Роль | Назначение |
|---|---|---|
| `admin@exser.local` | `ADMIN` | Администратор, модерация жалоб и разрешение споров (`DISPUTED`) |
| `customer@exser.local` | `USER` | Заказчик (есть открытые задания, заказы и отзывы) |
| `provider@exser.local` | `USER` | Частный исполнитель (опубликованные услуги, отклики, заказы) |
| `company@exser.local` | `USER` | Владелец сервисной компании «Чистый Дом Про» |

## Команды разработки

### Через `Makefile`
```bash
make up        # docker compose up --build
make down      # docker compose down
make migrate   # alembic upgrade head
make seed      # python -m scripts.seed
make test      # pytest
make lint      # ruff check .
```

### Локальный запуск тестов и проверок
```bash
# Backend
cd backend
ruff check .
pytest -v

# Frontend
cd frontend
npm run typecheck
npm run test
npm run build
```

## Документация

- [Архитектура и машина состояний](docs/ARCHITECTURE.md)
- [Схема базы данных и инварианты](docs/DATABASE.md)
- [Дорожная карта P0 → P1 → P2](docs/ROADMAP.md)
