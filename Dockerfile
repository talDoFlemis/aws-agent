FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim

RUN groupadd -r appuser && useradd -r -g appuser appuser

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
	UV_LINK_MODE=copy \
	PYTHONDONTWRITEBYTECODE=1 \
	PYTHONUNBUFFERED=1

COPY pyproject.toml uv.lock ./

RUN --mount=type=cache,target=/root/.cache/uv \
	--mount=type=bind,source=uv.lock,target=uv.lock \
	--mount=type=bind,source=pyproject.toml,target=pyproject.toml \
	uv sync --locked --no-install-project --no-editable --no-dev

RUN --mount=type=cache,target=/root/.cache/uv \
	uv sync --locked --no-editable

RUN mkdir -p /home/appuser && \
	chown -R appuser:appuser /app /home/appuser

COPY --chown=appuser:appuser . .

USER appuser

EXPOSE 8000

CMD ["/app/.venv/bin/fastapi", "run", "app/main.py"]