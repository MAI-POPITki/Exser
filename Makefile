.PHONY: up down migrate seed test lint

up:
	docker compose up --build

down:
	docker compose down

migrate:
	cd backend && alembic upgrade head

seed:
	cd backend && python -m scripts.seed

test:
	cd backend && pytest

lint:
	cd backend && ruff check .
