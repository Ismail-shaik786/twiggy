#!/usr/bin/env bash
set -euo pipefail

# Runs Flask API (:8000), Remote MCP (:8001), Genie Agent (:8002), and Nginx ($PORT)
# inside a single container suitable for Render Free, Hugging Face Spaces, or Koyeb.

export PORT="${PORT:-7860}"
export FLASK_ENV="${FLASK_ENV:-production}"
export TWIGGY_API_URL="http://127.0.0.1:8000"
export MCP_SERVER_URL="http://127.0.0.1:8001/mcp"
export MCP_HOST="127.0.0.1"
export MCP_PORT="8001"

if [ -z "${DATABASE_URL:-}" ]; then
  echo "ERROR: DATABASE_URL is required (use a free Neon PostgreSQL URL)." >&2
  exit 1
fi
if [ -z "${SECRET_KEY:-}" ] || [ -z "${JWT_SECRET_KEY:-}" ]; then
  echo "ERROR: SECRET_KEY and JWT_SECRET_KEY environment variables are required." >&2
  exit 1
fi

# Include host platform URLs in CORS / MCP allowed hosts when available.
EXTRA_HOST="${RENDER_EXTERNAL_HOSTNAME:-}"
if [ -n "$EXTRA_HOST" ]; then
  export MCP_ALLOWED_HOSTS="${MCP_ALLOWED_HOSTS:-${EXTRA_HOST},localhost:8001,127.0.0.1:8001}"
fi
if [ -z "${CORS_ORIGINS:-}" ] && [ -n "${RENDER_EXTERNAL_URL:-}" ]; then
  export CORS_ORIGINS="${RENDER_EXTERNAL_URL}"
fi

# Normalize postgres:// or postgresql:// URLs to postgresql+psycopg2:// for Alembic/SQLAlchemy.
DATABASE_URL="$(python3 -c '
import os
u = os.environ["DATABASE_URL"]
if u.startswith("postgres://"):
    u = "postgresql+psycopg2://" + u[len("postgres://"):]
elif u.startswith("postgresql://"):
    u = "postgresql+psycopg2://" + u[len("postgresql://"):]
print(u)
')"
export DATABASE_URL

echo "[twiggy] Running database migrations..."
(
  cd /app/backend
  FLASK_APP=run.py flask db upgrade --directory migrations
)

echo "[twiggy] Checking whether database is already seeded..."
NEEDS_SEED="$(python3 -c '
import sys
sys.path.insert(0, "/app/backend")
from app import create_app
from app.models.dish import Dish
from app.models.restaurant import Restaurant
app = create_app("production", config_overrides={"SIMULATOR_ENABLED": False})
with app.app_context():
    rc = Restaurant.query.count()
    dc = Dish.query.count()
    print("no" if (rc == 120 and dc == 3000) else "yes")
')"

if [ "$NEEDS_SEED" = "yes" ] || [ "${FORCE_RESEED:-false}" = "true" ]; then
  echo "[twiggy] Seeding dataset idempotently..."
  python3 /app/scripts/seed_database.py --env production
else
  echo "[twiggy] Database already seeded (120 restaurants, 3,000 dishes); skipping seed."
fi

sed "s/__PORT__/${PORT}/g" /app/docker/allinone-nginx.conf.template > /tmp/nginx.conf
mkdir -p /tmp/nginx_body /tmp/nginx_proxy /tmp/nginx_fastcgi /tmp/nginx_uwsgi /tmp/nginx_scgi

PIDS=()
cleanup() {
  for pid in "${PIDS[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup SIGTERM SIGINT EXIT

wait_for_url() {
  local name="$1"
  local url="$2"
  for _ in $(seq 1 40); do
    if curl -fsS --max-time 2 "$url" >/dev/null 2>&1; then
      echo "[twiggy] $name is ready."
      return 0
    fi
    sleep 1
  done
  echo "ERROR: $name failed to respond at $url" >&2
  return 1
}

echo "[twiggy] Starting Flask Commerce API on 127.0.0.1:8000..."
(
  cd /app/backend
  exec gunicorn -w 1 --threads 4 -b 127.0.0.1:8000 --timeout 60 run:app
) &
PIDS+=("$!")
wait_for_url "Flask API" "http://127.0.0.1:8000/health"

echo "[twiggy] Starting Remote MCP Server on 127.0.0.1:8001/mcp..."
(
  cd /app
  exec uvicorn mcp_server.server:app --host 127.0.0.1 --port 8001
) &
PIDS+=("$!")
wait_for_url "MCP Server" "http://127.0.0.1:8001/health"

echo "[twiggy] Starting Genie AI Agent on 127.0.0.1:8002..."
(
  cd /app
  exec gunicorn -w 1 --threads 4 -b 127.0.0.1:8002 --timeout 120 genie_agent.server:app
) &
PIDS+=("$!")
wait_for_url "Genie Agent" "http://127.0.0.1:8002/health"

echo "[twiggy] Starting Nginx on port ${PORT}..."
nginx -c /tmp/nginx.conf -g "daemon off;" &
PIDS+=("$!")

if [ -n "${RENDER_EXTERNAL_URL:-}" ]; then
  echo "[twiggy] Ready on Render: ${RENDER_EXTERNAL_URL}"
  echo "[twiggy] Remote MCP URL:  ${RENDER_EXTERNAL_URL}/mcp"
fi

# Exit container if any service process dies so the platform restarts it cleanly.
wait -n "${PIDS[@]}"
EXIT_CODE=$?
echo "[twiggy] A child process exited with code ${EXIT_CODE}; shutting down." >&2
exit "$EXIT_CODE"
