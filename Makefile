.PHONY: install-backend install-frontend dev-backend dev-frontend test up down

install-backend:
	cd apps/backend && python -m venv .venv && . .venv/Scripts/activate && pip install -r requirements.txt

install-frontend:
	cd apps/frontend && npm install

dev-backend:
	cd apps/backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd apps/frontend && npm run dev

test:
	cd apps/backend && pytest

up:
	docker compose -f infra/docker-compose.yml up --build

down:
	docker compose -f infra/docker-compose.yml down
