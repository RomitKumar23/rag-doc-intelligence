.PHONY: up down build logs test migrate shell-api

## Start all services
up:
	docker compose up --build

## Start in background
up-d:
	docker compose up --build -d

## Stop all services
down:
	docker compose down

## View logs
logs:
	docker compose logs -f

## Run tests
test:
	cd api && python -m pytest ../tests/ -v

## Run database migrations
migrate:
	docker compose exec api alembic upgrade head

## Open shell in api container
shell-api:
	docker compose exec api bash

## Generate a random JWT secret for .env
gen-secret:
	python3 -c "import secrets; print(secrets.token_hex(32))"

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'
