FROM ghcr.io/astral-sh/uv:0.12.3@sha256:2d890623d310b57771ce840f0da5eed5fc6d657da05ffaa45d82797b53fa3abc AS uv
FROM docker.io/library/python:3.13.15-slim-bookworm@sha256:2325bb286ec344af3e5898cc224b5844e2707ac6e26b1632516fd3edc84a5e26 AS runtime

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

CMD ["uvicorn", "main:app", "--app-dir", "/workspace/apps/backend/src", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--ws", "none"]

FROM runtime AS test
USER root
RUN uv sync --locked --group dev --no-install-project
COPY apps/backend/tests/ ./apps/backend/tests/
USER 65532:65532

FROM runtime AS production
