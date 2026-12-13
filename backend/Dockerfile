FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml ./
RUN uv sync --no-dev --no-install-project

COPY app ./app
RUN uv sync --no-dev

FROM python:3.12-slim-bookworm AS runtime

WORKDIR /app

RUN groupadd --system appuser && useradd --system --gid appuser --create-home appuser
COPY --from=builder --chown=appuser:appuser /app /app

ENV PATH="/app/.venv/bin:$PATH"
USER appuser

EXPOSE 8080

# TODO(security): Container orchestrators (Docker Compose / Cloud Run) require binding 0.0.0.0 inside the isolated container; local dev commands use 127.0.0.1.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
