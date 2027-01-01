.PHONY: up down test lint format migrate seed generate-api

up:
	docker compose -f infra/docker-compose.yml up -d

down:
	docker compose -f infra/docker-compose.yml down

migrate:
	cd backend && alembic upgrade head

seed:
	cd backend && python -m app.seed

test:
	cd backend && pytest

lint:
	cd backend && ruff check .
	cd frontend && npm run typecheck && npm run lint

format:
	cd backend && ruff format .
	cd frontend && npm run format

generate-api:
	cd frontend && npm run gen:api
