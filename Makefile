.PHONY: install build test lint format lint-test

install:
	poetry install

build:
	poetry build

test:
	poetry run pytest tests/ -vv

lint:
	poetry run mypy src/fmodel
	poetry run ruff check src/fmodel

format:
	poetry run ruff format src/fmodel
	poetry run ruff format tests/

lint-test:
	poetry run mypy tests
	poetry run ruff check tests --ignore=S101,D103,D100,D102,D101,D107
