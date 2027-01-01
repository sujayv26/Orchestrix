FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS client
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
COPY ops/notices.mjs ./
RUN npm run build && node notices.mjs

FROM ghcr.io/astral-sh/uv:0.12.5@sha256:e85be844203885286c60ffad8a858d48afb6c5a5c237ca0e67f12e74b8f174b1 AS uv
FROM python:3.11-slim-trixie@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d AS base
WORKDIR /srv
ENV PATH="/srv/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
FROM base AS dependencies
COPY --from=uv /uv /usr/local/bin/
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache --no-python-downloads

FROM dependencies AS checks
RUN uv sync --locked --no-cache --no-python-downloads

FROM base AS runtime
RUN /usr/local/bin/python -m pip uninstall -y setuptools wheel pip
COPY --from=dependencies /srv/.venv .venv
COPY backend/app app
COPY backend/migrations migrations
COPY backend/alembic.ini ./
# The runtime is read-only. Compile imports at build time to spare cold-start CPU.
RUN python -m compileall -q -j 2 /srv/app /srv/.venv/lib/python3.11/site-packages
COPY --from=client /ui/dist web
ENV ORCHESTRIX_ENVIRONMENT=production PGSSLROOTCERT=/etc/ssl/certs/ca-certificates.crt
USER 10001:10001
EXPOSE 8000
CMD ["sh", "-ec", "exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port \"${PORT:-8000}\" --no-access-log --no-proxy-headers --limit-concurrency 32 --timeout-graceful-shutdown 20"]
