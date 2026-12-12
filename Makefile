.PHONY: setup check lint typecheck test ejemplo api front evaluar docker

setup:
	uv python install 3.11
	uv sync --all-extras
	@test -f .env || (cp .env.example .env && echo "Creado .env desde .env.example: agrega tu llave de API")

check: lint typecheck test

lint:
	uv run ruff check .
	uv run ruff format --check .

typecheck:
	uv run mypy

test:
	uv run pytest

ejemplo:
	uv run python -m alcora.demo

api:
	uv run uvicorn alcora.api.main:app --reload --host 127.0.0.1 --port 8000

front:
	cd frontend && npm run dev

evaluar:
	uv run python -m alcora.evaluar

docker:
	docker compose up --build
