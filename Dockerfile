# Stage 1: Build AuraRupee React/Three.js SPA
FROM node:22-alpine AS frontend-builder
WORKDIR /frontend
COPY frontend/AuraRupee/package*.json ./
RUN npm install --legacy-peer-deps
COPY frontend/AuraRupee/ ./
RUN npm run build

# Stage 2: Unified FastAPI + AI Engine + Static Frontend Server
FROM python:3.11-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AURARUPEE_STATIC_DIR=/app/static \
    PORT=8000

COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY ai /app/ai
COPY backend/app /app/app
COPY --from=frontend-builder /frontend/dist /app/static

EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
