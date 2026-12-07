# Developer shortcuts (see docs/implementation/PHASE_1_IMPLEMENTATION_REPORT.md)
.PHONY: up admin test test-structure test-frontend
up:
	docker compose up --build -d
admin:
	docker compose exec api python -m app.cli create-admin --email $(EMAIL)
test:
	python3 -m pytest tests -q
test-structure:
	python3 -m pytest tests/structural -q
test-frontend:
	cd frontend && npm test
