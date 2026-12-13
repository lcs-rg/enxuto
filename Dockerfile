# Stage 1: build estático do front-end React + Vite + TypeScript + Tailwind
FROM node:22-alpine AS frontend-builder
WORKDIR /frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# Stage 2: runtime Python 3.11 enxuto (FastAPI + LangGraph + KB + MCP stdio + frontend/dist)
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860

# Usuário não-root (UID 1000) exigido pelo Hugging Face Spaces Docker SDK
RUN useradd -m -u 1000 user
WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY --chown=user:user enxuto/ ./enxuto/
COPY --chown=user:user mcp_server/ ./mcp_server/
COPY --chown=user:user kb/ ./kb/
COPY --chown=user:user --from=frontend-builder /frontend/dist ./frontend/dist

USER user

EXPOSE 7860

CMD ["sh", "-c", "uvicorn enxuto.app:app --host 0.0.0.0 --port ${PORT:-7860}"]
