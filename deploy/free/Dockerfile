# The whole app in one container, for free hosts that give you a single small service.
# Build from the repository root:  docker build -f deploy/free/Dockerfile -t tutornest-free .
FROM node:22-slim AS web
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1 BACKEND_URL=http://127.0.0.1:8000
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 NEXT_TELEMETRY_DISABLED=1 \
    NODE_ENV=production BACKEND_URL=http://127.0.0.1:8000 MALLOC_ARENA_MAX=2
COPY --from=web /usr/local/bin/node /usr/local/bin/node

WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install -r requirements.txt
COPY backend/ ./
# Compiled ahead of time, so a small CPU does not have to do it on every start.
RUN python -m compileall -q app alembic

WORKDIR /app/web
COPY --from=web /web/.next/standalone ./
COPY --from=web /web/.next/static ./.next/static
COPY --from=web /web/public ./public

COPY deploy/free/start.sh /app/start.sh
RUN useradd --create-home appuser \
    && mkdir -p /app/backend/storage/private /app/web/.next/cache \
    && chown -R appuser /app/backend/storage /app/web/.next/cache
USER appuser
WORKDIR /app
EXPOSE 10000
CMD ["bash", "/app/start.sh"]
