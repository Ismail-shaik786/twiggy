#!/usr/bin/env bash
set -euo pipefail

# One-command deployment script for Twiggy + Genie on an Oracle Cloud Always Free Ubuntu VM.
# Installs Docker (if needed), opens HTTP/HTTPS firewall ports, writes .env.oracle with
# fresh random secrets, builds all containers, and starts the stack behind Caddy HTTPS.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

COMPOSE_FILE="docker-compose.oracle.yml"
ENV_FILE=".env.oracle"

echo "=== Twiggy + Genie — Oracle Cloud 24/7 Deployment Setup ==="

# 1. Install Docker & Compose plugin if missing
if ! command -v docker >/dev/null 2>&1; then
  echo "[1/5] Installing Docker Engine and Compose plugin..."
  sudo apt-get update -y
  sudo apt-get install -y ca-certificates curl gnupg openssl
  sudo install -m 0755 -d /etc/apt/keyrings
  if [ ! -f /etc/apt/keyrings/docker.gpg ]; then
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
    sudo chmod a+r /etc/apt/keyrings/docker.gpg
  fi
  ARCH="$(dpkg --print-architecture)"
  CODENAME="$(. /etc/os-release && echo "${VERSION_CODENAME}")"
  echo "deb [arch=${ARCH} signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu ${CODENAME} stable" \
    | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
  sudo apt-get update -y
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  sudo systemctl enable --now docker
else
  echo "[1/5] Docker already installed: $(docker --version)"
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "ERROR: Docker Compose v2 plugin is required." >&2
  exit 1
fi

DOCKER="docker"
if ! docker info >/dev/null 2>&1; then
  DOCKER="sudo docker"
fi

# 2. Open TCP 80 and 443 in OS firewall (Oracle Ubuntu blocks these by default)
echo "[2/5] Ensuring ports 80 and 443 are open in OS firewall..."
if command -v ufw >/dev/null 2>&1 && sudo ufw status | grep -q "Status: active"; then
  sudo ufw allow 80/tcp >/dev/null || true
  sudo ufw allow 443/tcp >/dev/null || true
fi
if command -v iptables >/dev/null 2>&1; then
  for PORT in 80 443; do
    if ! sudo iptables -C INPUT -p tcp --dport "$PORT" -j ACCEPT >/dev/null 2>&1; then
      sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport "$PORT" -j ACCEPT || \
        sudo iptables -I INPUT -p tcp --dport "$PORT" -j ACCEPT
    fi
  done
  if command -v netfilter-persistent >/dev/null 2>&1; then
    sudo netfilter-persistent save >/dev/null || true
  fi
fi

# 3. Create .env.oracle on first run (never overwrites an existing file)
if [ ! -f "$ENV_FILE" ]; then
  echo "[3/5] Configuring production environment ($ENV_FILE)..."
  DETECTED_IP="$(curl -fsSL --max-time 5 https://api.ipify.org || true)"
  DEFAULT_DOMAIN=""
  if [ -n "$DETECTED_IP" ]; then
    DEFAULT_DOMAIN="$(echo "$DETECTED_IP" | tr '.' '-').sslip.io"
  fi

  read -rp "Public domain [press Enter for ${DEFAULT_DOMAIN:-required}]: " INPUT_DOMAIN
  APP_DOMAIN="${INPUT_DOMAIN:-$DEFAULT_DOMAIN}"
  if [ -z "$APP_DOMAIN" ]; then
    echo "ERROR: APP_DOMAIN is required (e.g., 129-154-10-20.sslip.io or twiggy.example.com)." >&2
    exit 1
  fi

  read -rsp "Gemini API key (leave blank for deterministic mode): " GEMINI_API_KEY
  echo ""

  if [ -n "$GEMINI_API_KEY" ]; then
    LLM_PROVIDER="gemini"
    LLM_MODEL="gemini-3.5-flash-lite"
  else
    LLM_PROVIDER="deterministic"
    LLM_MODEL=""
  fi

  POSTGRES_PASSWORD="$(openssl rand -hex 24)"
  SECRET_KEY="$(openssl rand -hex 32)"
  JWT_SECRET_KEY="$(openssl rand -hex 32)"

  cat > "$ENV_FILE" <<EOF
APP_DOMAIN=${APP_DOMAIN}
POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
SECRET_KEY=${SECRET_KEY}
JWT_SECRET_KEY=${JWT_SECRET_KEY}
ENFORCE_OPERATING_HOURS=false
SIMULATOR_STEP_SECONDS=10
RATE_LIMIT_REQUESTS_PER_MINUTE=240
RATE_LIMIT_AUTH_PER_MINUTE=60
LLM_PROVIDER=${LLM_PROVIDER}
LLM_MODEL=${LLM_MODEL}
GEMINI_API_KEY=${GEMINI_API_KEY}
EOF
  chmod 600 "$ENV_FILE"
  echo "Created $ENV_FILE (mode 600)."
else
  echo "[3/5] Using existing $ENV_FILE."
fi

# shellcheck disable=SC1090
source "$ENV_FILE"

# 4. Build and launch stack
echo "[4/5] Building and starting all 7 containers (first build takes ~3-6 min)..."
$DOCKER compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" up --build -d

# 5. Wait for public HTTPS health checks
echo "[5/5] Waiting for backend and Genie to become healthy via https://${APP_DOMAIN} ..."
READY=0
for i in $(seq 1 30); do
  if curl -fsS --max-time 5 "https://${APP_DOMAIN}/api/health" >/dev/null 2>&1 \
    && curl -fsS --max-time 5 "https://${APP_DOMAIN}/api/genie/status" >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 5
done

echo ""
if [ "$READY" -eq 1 ]; then
  echo "=== DEPLOYMENT LIVE ==="
  echo "Web App:      https://${APP_DOMAIN}"
  echo "API Health:   https://${APP_DOMAIN}/api/health"
  echo "Genie Status: https://${APP_DOMAIN}/api/genie/status"
  echo "Remote MCP:   https://${APP_DOMAIN}/mcp"
else
  echo "Containers started, but HTTPS health check timed out."
  echo "Make sure Oracle Cloud VCN Security List allows TCP Ingress on ports 80 and 443."
  echo "Check logs with:"
  echo "  $DOCKER compose -f $COMPOSE_FILE --env-file $ENV_FILE ps"
  echo "  $DOCKER compose -f $COMPOSE_FILE --env-file $ENV_FILE logs -f caddy backend"
fi
