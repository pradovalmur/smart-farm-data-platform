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
	uv sync --locked --all-extras

lint:
	uv run --locked --all-extras ruff check .

format:
	uv run --locked --all-extras ruff format .

format-check:
	uv run --locked --all-extras ruff format --check .

type-check:
	uv run --locked --all-extras mypy src/ tests/ migrations/ scripts/

test:
	uv run --locked --all-extras pytest

test-unit:
	uv run --locked --all-extras pytest -m unit

test-integration:
	uv run --locked --all-extras pytest -m integration

coverage:
	uv run --locked --all-extras pytest --cov=smart_farm --cov-report=term-missing --cov-report=html

check: lint format-check type-check test

.PHONY: integration

integration:
	bash scripts/run_integration_tests.sh

.PHONY: simulator-install simulator-check simulator-coverage

simulator-install:
	cd simulator && uv sync --locked

simulator-check:
	cd simulator && uv run --locked ruff check .
	cd simulator && uv run --locked ruff format --check .
	cd simulator && uv run --locked mypy src/ tests/
	cd simulator && uv run --locked pytest

simulator-coverage:
	cd simulator && uv run --locked pytest --cov=smart_farm_simulator --cov-report=term-missing
