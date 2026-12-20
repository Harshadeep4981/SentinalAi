FROM node:22-alpine AS frontend-build
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY backend/requirements.txt /tmp/requirements.txt
COPY backend/constraints.txt /tmp/constraints.txt

RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && useradd --uid 10001 --create-home sentinel

COPY backend/ ./backend/
COPY fixtures/development/ ./fixtures/development/
COPY --from=frontend-build /src/frontend/dist/ ./frontend/dist/

RUN chown -R sentinel:sentinel /app
USER sentinel
EXPOSE 10000

CMD ["sh", "-c", "exec uvicorn backend.app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]