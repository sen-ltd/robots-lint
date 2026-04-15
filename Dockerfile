# syntax=docker/dockerfile:1.6

# --- builder stage -----------------------------------------------------------
FROM python:3.12-alpine AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

# httpx is pure Python — no compilers needed.
COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir --prefix=/install ".[dev]" \
    && find /install -name "__pycache__" -type d -exec rm -rf {} + \
    && find /install -name "tests" -type d -exec rm -rf {} +

# --- final stage -------------------------------------------------------------
FROM python:3.12-alpine AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/usr/local/bin:$PATH \
    PYTEST_ADDOPTS="--rootdir=/app /app/tests"

COPY --from=builder /install /usr/local

WORKDIR /app
COPY src ./src
COPY tests ./tests
COPY pyproject.toml README.md LICENSE ./

RUN adduser -D -s /bin/sh runner \
    && mkdir -p /work \
    && chown -R runner:runner /app /work
USER runner

WORKDIR /work

ENTRYPOINT ["robots-lint"]
CMD ["--help"]
