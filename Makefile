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
	@echo "  make simulator-install      Install simulator dependencies"
	@echo "  make simulator-check        Run simulator quality checks"
	@echo "  make simulator-coverage     Run simulator unit tests with coverage"
	@echo "  make simulator-integration  Run simulator integration tests"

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

.PHONY: simulator-install simulator-check simulator-coverage simulator-integration

simulator-install:
	cd simulator && uv sync --locked

simulator-check:
	cd simulator && uv run --locked ruff check .
	cd simulator && uv run --locked ruff format --check .
	cd simulator && uv run --locked mypy src/ tests/ integration_tests/
	cd simulator && uv run --locked pytest

simulator-coverage:
	cd simulator && uv run --locked pytest tests/ --cov=smart_farm_simulator --cov-report=term-missing --cov-branch --cov-fail-under=100

simulator-integration:
	docker compose up -d --wait --wait-timeout 120
	cd simulator && uv run --locked pytest integration_tests/ --no-cov -v

.PHONY: report report-help

report:
	bash scripts/generate_daily_report.sh $(DATE)

report-help:
	docker compose run --rm --no-deps -T api smart-farm-report --help

.PHONY: reporting-integration reporting-benchmark

reporting-integration:
	docker compose up -d --build --wait --wait-timeout 120
	docker compose exec -T api python - < scripts/validate_reporting_database.py
	docker compose exec -T api python - < scripts/validate_reporting_interfaces.py

REPORT_DATE ?= 2024-07-10
REPORT_ITERATIONS ?= 30

reporting-benchmark:
	docker compose exec -T \
		-e REPORT_DATE="$(REPORT_DATE)" \
		-e REPORT_ITERATIONS="$(REPORT_ITERATIONS)" \
		api python - < scripts/benchmark_reporting.py
