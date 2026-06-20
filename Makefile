.PHONY: help up down logs build migrate revision test lint format typecheck security backend-shell

help:
	@echo "Market Analyser — developer commands"
	@echo "  make up            Start all infra + backend (docker compose)"
	@echo "  make down          Stop all services"
	@echo "  make logs          Tail backend logs"
	@echo "  make migrate       Apply DB migrations"
	@echo "  make revision m=.. Autogenerate a migration"
	@echo "  make test          Run backend test suite with coverage"
	@echo "  make lint          Ruff lint"
	@echo "  make format        Ruff format"
	@echo "  make typecheck     mypy type check"
	@echo "  make security      Bandit security scan"

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f backend

build:
	docker compose build

migrate:
	docker compose exec backend alembic upgrade head

revision:
	docker compose exec backend alembic revision --autogenerate -m "$(m)"

test:
	cd backend && pytest --cov=app --cov-report=term-missing

lint:
	cd backend && ruff check app tests

format:
	cd backend && ruff format app tests

typecheck:
	cd backend && mypy app

security:
	cd backend && bandit -r app -c pyproject.toml
