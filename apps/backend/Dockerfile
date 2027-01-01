FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv
FROM docker.io/library/python:3.15.3-slim-bookworm@sha256:d774b04182cb28e408cc2857045ca7de23fcd4e813e901ea7c7038c0f43c8017 AS runtime

COPY --from=uv /uv /uvx /bin/

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:${PATH}"

WORKDIR /workspace

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY apps/backend/src/ ./apps/backend/src/
COPY apps/backend/alembic.ini apps/backend/alembic.ini
COPY apps/backend/migrations/ apps/backend/migrations/

USER 65532:65532

CMD ["uvicorn", "main:app", "--app-dir", "/workspace/apps/backend/src", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime AS test
USER root
RUN uv sync --locked --group dev --no-install-project
COPY apps/backend/tests/ ./apps/backend/tests/
USER 65532:65532

FROM runtime AS production
