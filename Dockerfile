# ==========================================
# Stage 1: Build React frontend
# ==========================================

FROM node:22-bookworm-slim AS frontend-builder

WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json ./

RUN npm ci

COPY frontend/ ./

RUN npm run build


# ==========================================
# Stage 2: Python production application
# ==========================================

FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PORT=8000

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt

RUN pip install --no-cache-dir \
    -r backend/requirements.txt

COPY backend/app ./backend/app

COPY --from=frontend-builder \
    /app/frontend/dist \
    /app/frontend/dist

COPY evaluation/results/summary.json \
    ./evaluation/results/summary.json

COPY evaluation/results/cost_analysis.json \
    ./evaluation/results/cost_analysis.json

RUN mkdir -p /app/data

WORKDIR /app/backend

EXPOSE 8000

CMD ["sh", "-c", "exec python -m uvicorn app.deployment:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-access-log"]