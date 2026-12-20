.PHONY: test format format-check lint lint-fix types check docker-build

test:
	python -m unittest discover -s tests -v

format:
	python -m ruff format .

format-check:
	python -m ruff format --check .

lint:
	python -m ruff check .

lint-fix:
	python -m ruff check --fix .

types:
	python -m mypy bot

check: format-check lint types test

docker-build:
	docker build -t pizza-order-bot .
