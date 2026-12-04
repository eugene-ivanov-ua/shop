FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /bin/uv
ENV PATH="/app/.venv/bin:$PATH"
WORKDIR /app

# Dependencies come first, so a change in the source does not install them again.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project
COPY . .
RUN uv sync --locked

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "shop.app:create_app()"]
