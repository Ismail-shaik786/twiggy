# Deploy Twiggy + Genie 24/7 Free on Oracle Cloud Always Free

This guide deploys the full stack (PostgreSQL 16, Redis 7, Flask API, Remote MCP Server, Genie AI Agent, React frontend via Nginx, and automatic Let's Encrypt HTTPS via Caddy) on a single **Oracle Cloud Always Free** Ubuntu VM — always on 24/7 with no sleep timers.

## 1. Create the Free Oracle Cloud VM

1. Sign up for [Oracle Cloud Free Tier](https://www.oracle.com/cloud/free/) (requires card verification; stays free within Always Free limits).
2. Go to **Compute → Instances → Create instance**:
   - **Image:** Ubuntu 24.04 (or 22.04) Minimal/Standard (`aarch64` Ampere or `x86_64`)
   - **Shape:** **VM.Standard.A1.Flex** (Ampere, Always Free eligible) — `2 OCPUs`, `12 GB RAM` (or up to `4 OCPUs`, `24 GB RAM`)
   - **Networking:** Ensure **Assign a public IPv4 address** is enabled
   - **SSH Keys:** Download your private key (`.key`) or paste your public key
3. Click **Create** and copy the instance's **Public IP address**.

## 2. Open Ports 80 and 443 in Oracle Cloud Networking

1. On the instance page, click its **Subnet** → open the **Default Security List** → **Add Ingress Rules**:
   - Rule 1: Source CIDR `0.0.0.0/0`, IP Protocol `TCP`, Destination Port Range `80`
   - Rule 2: Source CIDR `0.0.0.0/0`, IP Protocol `TCP`, Destination Port Range `443`

*(Do not open ports `5432`, `6379`, `8000`, `8001`, or `8002` — all backend services stay private inside Docker.)*

## 3. Rotate Your Gemini API Key (Recommended)

Before deploying, generate a fresh API key in [Google AI Studio](https://aistudio.google.com/) and delete any old key previously shared in chat or screenshots.

## 4. Deploy with One Script

SSH into your VM and run:

```bash
ssh -i /path/to/oracle.key ubuntu@<PUBLIC_IP>

git clone https://github.com/Ismail-shaik786/twiggy.git
cd twiggy
bash scripts/oracle_deploy.sh
```

What the script asks for:
- **Public domain:** Press **Enter** to accept the automatic free HTTPS domain (`<ip-with-dashes>.sslip.io`), or enter a custom domain whose DNS `A` record already points to `<PUBLIC_IP>`.
- **Gemini API key:** Paste your rotated key (input is hidden), or press **Enter** to run Genie in free `deterministic` mode.

The script automatically:
- Installs Docker Engine & Compose v2
- Opens ports `80` and `443` in the Ubuntu firewall (`ufw`/`iptables`)
- Generates random `POSTGRES_PASSWORD`, `SECRET_KEY`, and `JWT_SECRET_KEY` in `.env.oracle` (`chmod 600`)
- Builds and starts all 7 containers with `restart: unless-stopped`
- Runs Alembic migrations & idempotently seeds all 120 restaurants and 3,000 dishes
- Provisions a valid Let's Encrypt HTTPS certificate via Caddy

When complete, share:
- **App URL:** `https://<APP_DOMAIN>`
- **Remote MCP URL:** `https://<APP_DOMAIN>/mcp`

## 5. Updating & Operations

```bash
# Pull latest changes and redeploy
cd ~/twiggy
git pull
docker compose -f docker-compose.oracle.yml --env-file .env.oracle up --build -d

# Check container status & logs
docker compose -f docker-compose.oracle.yml --env-file .env.oracle ps
docker compose -f docker-compose.oracle.yml --env-file .env.oracle logs -f backend genie_agent caddy

# Update Gemini API key (edit .env.oracle, then recreate genie_agent)
nano .env.oracle
docker compose -f docker-compose.oracle.yml --env-file .env.oracle up -d genie_agent
```

## Notes
- `ENFORCE_OPERATING_HOURS=false` is enabled by default in `.env.oracle` so testers in any timezone can place orders at any time.
- Remember not to commit `.env.oracle` (it is already in `.gitignore`).
- If Oracle returns "Out of capacity" when creating an Ampere A1 VM, try a different Availability Domain or `1 OCPU / 6 GB RAM` (still plenty for this stack).
