# Backend image used by api, tool-worker, scheduler-worker and service-worker. Build context = repository root
# (docker-compose.yml) so backend/, workers/, manifests/ and config/ are all in the image. Runs as non-root.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends util-linux && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 uip
WORKDIR /app
COPY backend/pyproject.toml backend/pyproject.toml
COPY backend/app backend/app
COPY backend/builtin_tools backend/builtin_tools
RUN pip install --no-cache-dir ./backend
COPY backend/alembic.ini backend/alembic.ini
COPY backend/alembic backend/alembic
COPY workers workers
COPY manifests manifests
COPY config config
ENV PYTHONPATH=/app/backend:/app PYTHONUNBUFFERED=1 UIP_DATA_DIR=/data
RUN mkdir -p /data && chown uip /data
USER uip
WORKDIR /app/backend
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
