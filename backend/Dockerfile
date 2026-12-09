# One image for the API and the worker. Build context: backend/.
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && apt-get clean \
    && find /var/lib/apt/lists -type f -delete

COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app

# Dependencies first: this layer is cached until the lock file changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project \
    --extra asr --extra api --extra llm --extra mcp --extra agent --extra tracing

COPY app ./app
COPY evals ./evals
RUN uv sync --frozen --no-dev \
    --extra asr --extra api --extra llm --extra mcp --extra agent --extra tracing

RUN useradd --create-home --uid 10001 clipforge && mkdir /data && chown clipforge /data
USER clipforge
ENV CLIPFORGE_DATA_DIR=/data
EXPOSE 8000

# API default. The worker service overrides this command.
# uvicorn comes with the `mcp` extra.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
