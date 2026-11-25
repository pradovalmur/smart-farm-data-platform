.PHONY: help install lint format format-check type-check test test-unit test-integration coverage check

help:
	@echo "Available commands:"
	@echo "  make install           Install dependencies"
	@echo "  make lint              Run Ruff linting"
	@echo "  make format            Format source code"
	@echo "  make format-check      Check code formatting"
	@echo "  make type-check        Run Mypy"
	@echo "  make test              Run all tests"
	@echo "  make test-unit         Run unit tests"
	@echo "  make test-integration  Run integration tests"
	@echo "  make coverage          Run tests with coverage"
	@echo "  make check             Run all quality checks"

install:
	uv sync --locked

lint:
	uv run --locked ruff check .

format:
	uv run --locked ruff format .

format-check:
	uv run --locked ruff format --check .

type-check:
	uv run --locked mypy src/ tests/

test:
	uv run --locked pytest

test-unit:
	uv run --locked pytest -m unit

test-integration:
	uv run --locked pytest -m integration

coverage:
	uv run --locked pytest --cov=smart_farm --cov-report=term-missing --cov-report=html

check: lint format-check type-check test
