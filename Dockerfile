# ─────────────────────────────────────────────────────────────────────────────
# Stage 1 — dependency builder
# Install Poetry and resolve/export dependencies into a virtual environment.
# Keeping this separate from the runtime image avoids shipping build tools.
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

# Prevent Python from writing .pyc files and buffering stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    POETRY_VERSION=1.8.3 \
    POETRY_HOME="/opt/poetry" \
    POETRY_VIRTUALENVS_IN_PROJECT=true \
    POETRY_NO_INTERACTION=1

# Install system build dependencies (needed for psycopg2 native fallback)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Poetry via the official installer
RUN curl -sSL https://install.python-poetry.org | python3 -
ENV PATH="$POETRY_HOME/bin:$PATH"

WORKDIR /app

# Copy dependency manifests first — lets Docker cache the layer when code
# changes but dependencies have not.
COPY pyproject.toml poetry.lock* ./

# Sync the lock file with pyproject.toml if they have drifted (e.g. after
# adding a new dependency locally without running `poetry lock`).
# --no-update preserves currently locked versions — only adds missing entries.
RUN poetry lock --no-update

# Install production dependencies only (no dev extras) into .venv
RUN poetry install --only main --no-root

# ─────────────────────────────────────────────────────────────────────────────
# Stage 2 — runtime image
# Slim image with only the installed venv copied over — no build tools.
# ─────────────────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    # Add /app to Python's module search path so `import app` resolves
    # regardless of where the process is launched from.
    PYTHONPATH="/app"

# Runtime system libraries:
#   libpq5        — psycopg2 PostgreSQL driver
#   curl          — health check probe in docker-compose
# Playwright's --with-deps installs its own Chromium system libs (libnss,
# libglib, etc.) so we do NOT need to list them manually here.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy the pre-built virtual environment from the builder stage
COPY --from=builder /app/.venv /app/.venv

# Copy application source
COPY . .

# ── Install Playwright Chromium browser ──────────────────────────────────────
# Must run as root BEFORE switching to appuser so system deps can be
# installed. PLAYWRIGHT_BROWSERS_PATH puts the binaries in a fixed location
# that the non-root appuser can read.
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN /app/.venv/bin/playwright install chromium --with-deps \
    && chmod -R 755 /ms-playwright

# Create a non-root user for security hardening
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser
USER appuser

EXPOSE 8000

# Run Alembic migrations then start Uvicorn.
# In production, consider splitting migration and server into separate steps
# (e.g. a Kubernetes init container) so migrations don't block rolling deploys.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
