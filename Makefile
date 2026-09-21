.PHONY: up down logs backend-test smoke cli-install

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f

backend-test:
	cd backend && pytest -q

smoke:
	cd backend && PYTHONPATH=. python ../scripts/smoke_backend.py

cli-install:
	python -m pip install -e ./cli
