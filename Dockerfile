FROM python:3.11-slim

# Dependencias del sistema para WeasyPrint
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --all-extras --no-install-project

COPY src ./src
COPY data ./data
RUN uv sync --locked --no-dev --all-extras

EXPOSE 8000
CMD ["uv", "run", "--no-sync", "uvicorn", "alcora.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
