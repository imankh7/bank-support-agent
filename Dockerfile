# Maple Ledger Bank assistant: web API and chat page.
# Build:  docker build -t bank-agent .
# Run:    see README.md (needs ~/.aws mounted and BANK_API_KEY set)

FROM python:3.13-slim

# Same uv version as on the Mac, so `uv.lock` resolves the same way.
COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

# Dependencies first, in their own layer: they change rarely, so a code
# change doesn't reinstall chromadb and boto3 on every build.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project

COPY src ./src
RUN uv sync --locked --no-dev

# The search index is built on the Mac with `uv run python -m bank_agent.ingest`.
COPY .chroma ./.chroma

# Run as a normal user, not root. It owns only what it needs to write:
# the index (Chroma opens it read-write), the database and the latency log.
RUN useradd --create-home app \
    && mkdir -p data logs \
    && chown -R app:app .chroma data logs
USER app

ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
CMD ["bank-agent-api"]
