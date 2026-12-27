FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FPK_AI_MODE=disabled

WORKDIR /app

# Create non-root user
RUN groupadd --system fpk && useradd --system --gid fpk --create-home fpk

COPY pyproject.toml uv.lock ./
COPY packages/fpk-core ./packages/fpk-core
COPY packages/fpk-cli ./packages/fpk-cli
COPY apps/api ./apps/api
COPY examples/benchmarks ./examples/benchmarks

RUN pip install --upgrade pip && \
    pip install ./packages/fpk-core ./apps/api

RUN mkdir -p /app/apps/api/data && chown -R fpk:fpk /app

USER fpk
WORKDIR /app/apps/api

ENV FPK_REPO_ROOT=/app

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn fpk_api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
