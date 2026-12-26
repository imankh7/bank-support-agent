FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project

COPY src ./src
RUN uv sync --locked --no-dev

COPY .chroma ./.chroma

RUN useradd --create-home app \
    && mkdir -p data logs \
    && chown -R app:app .chroma data logs
USER app

ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
CMD ["bank-agent-api"]
