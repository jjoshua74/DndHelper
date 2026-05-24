# ---------- Stage 1: Build frontend ----------
FROM node:20-slim AS frontend-build

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# ---------- Stage 2: Backend + serve static ----------
FROM python:3.12-slim

WORKDIR /app

# Copy backend code + pyproject.toml, then install
COPY backend/pyproject.toml ./
COPY backend/app ./app
COPY backend/alembic.ini ./alembic.ini
RUN pip install --no-cache-dir .

# Copy built frontend into static dir
COPY --from=frontend-build /frontend/dist ./static

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
