# Developer shortcuts
.PHONY: up test-structure
up:
	docker compose up --build
test-structure:
	python3 -m pytest tests/structural -q
