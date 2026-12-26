# Build context: repo root (so config/ is available).
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.9.23 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/home/app/.cache/huggingface

WORKDIR /app/backend

# Dependencies first (cached layer), then the project itself.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --extra local-models --no-install-project

COPY backend/ ./
RUN uv sync --locked --no-dev --extra local-models

COPY config/ /app/config/

# The model cache directory exists before the volume mounts, so the volume is owned by app.
RUN useradd --create-home --uid 1000 app && mkdir -p /home/app/.cache/huggingface \
    && chown -R app:app /home/app/.cache
USER app

# Safe by default: refuses development settings (production_checks.py); docker-compose.yml overrides it.
ENV APP_ENV=production
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn --factory erp_ask.main:create_app --host 0.0.0.0 --port 8000 --no-access-log --no-server-header --limit-concurrency 100"]
