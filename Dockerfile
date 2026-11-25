ARG PYTHON_BUILDER_IMAGE=python:3.12-slim-trixie
ARG PYTHON_RUNTIME_IMAGE=python:3.12-slim-trixie

# Shared build environment
FROM ${PYTHON_BUILDER_IMAGE} AS builder

USER 0

COPY --from=ghcr.io/astral-sh/uv:0.9.27 /uv /usr/local/bin/uv

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

COPY pyproject.toml uv.lock README.md ./


# API dependencies
FROM builder AS api-builder

RUN uv sync --locked --no-dev --extra api --no-install-project

COPY src/ ./src/

RUN uv sync --locked --no-dev --extra api --no-editable


# Simulator dependencies
FROM builder AS simulator-builder

RUN uv sync --locked --no-dev --extra simulator --no-install-project

COPY src/ ./src/

RUN uv sync --locked --no-dev --extra simulator --no-editable


# Migration dependencies
FROM builder AS migrations-builder

RUN uv sync --locked --no-dev --extra migrations --no-install-project

COPY src/ ./src/

RUN uv sync --locked --no-dev --extra migrations --no-editable


# Shared runtime
FROM ${PYTHON_RUNTIME_IMAGE} AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH" \
    HOME="/tmp"

WORKDIR /app

USER 65532:65532

CMD ["python"]


# Simulator runtime
FROM runtime AS simulator

COPY --from=simulator-builder /app/.venv /app/.venv


# Migrations runtime
FROM runtime AS migrations

COPY --from=migrations-builder /app/.venv /app/.venv

COPY alembic.ini /app/alembic.ini

COPY migrations/ /app/migrations/

CMD ["python", "-m", "alembic", "upgrade", "head"]


# API runtime
FROM runtime AS api

COPY --from=api-builder /app/.venv /app/.venv

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "smart_farm.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
