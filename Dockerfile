# All-in-one single-container build for free no-credit-card hosts
# (Render Free, Hugging Face Spaces, Koyeb, etc.).
# Bundles Nginx + React SPA + Flask API + Remote MCP Server + Genie AI Agent
# behind a single configurable $PORT (default 7860 for Hugging Face Spaces).
# Connect an external free PostgreSQL database (e.g., Neon) via DATABASE_URL.

FROM node:22-alpine AS frontend-builder
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci || npm install
COPY frontend ./
ENV VITE_API_URL="" \
    VITE_GENIE_URL="" \
    VITE_MCP_URL=""
RUN npm run build

FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    FLASK_ENV=production \
    TWIGGY_API_URL=http://127.0.0.1:8000 \
    MCP_SERVER_URL=http://127.0.0.1:8001/mcp \
    MCP_HOST=127.0.0.1 \
    MCP_PORT=8001

RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./backend/requirements.txt
COPY mcp_server/requirements.txt ./mcp_server/requirements.txt
COPY genie_agent/requirements.txt ./genie_agent/requirements.txt
RUN pip install --no-cache-dir \
    -r backend/requirements.txt \
    -r mcp_server/requirements.txt \
    -r genie_agent/requirements.txt

COPY backend ./backend
COPY mcp_server ./mcp_server
COPY genie_agent ./genie_agent
COPY dataset ./dataset
COPY scripts ./scripts
COPY --from=frontend-builder /build/dist /usr/share/nginx/html
COPY docker/allinone-nginx.conf.template /app/docker/allinone-nginx.conf.template
COPY docker/allinone-start.sh /app/docker/allinone-start.sh

RUN chmod +x /app/docker/allinone-start.sh \
    && mkdir -p /app/dataset/processed \
    && chmod -R a+rwX /app/dataset/processed \
    && chmod -R a+rX /app /usr/share/nginx/html

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
  CMD curl -fsS "http://127.0.0.1:${PORT}/healthz" || exit 1

CMD ["/app/docker/allinone-start.sh"]
