# Development image: hot reload and test tools. Not for production.
FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH=/opt/venv/bin:$PATH

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked

COPY app ./app
COPY tests ./tests
RUN useradd --create-home dev && chown -R dev /app
USER dev

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--reload", "--reload-dir", "app"]
