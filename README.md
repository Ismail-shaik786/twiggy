# Twiggy + Genie — AI-Powered Food Commerce Platform with Remote MCP

Twiggy is a complete, secure, full-stack food delivery commerce platform powered by **Genie**, an AI conversational ordering assistant. Both Genie and external MCP clients (Claude Desktop, Cursor, MCP Inspector) interact with Twiggy through the **exact same Remote MCP server (`/mcp`)** over **Streamable HTTP** with **Bearer-token authentication**, backed by a **Python Flask Commerce API** enforcing all dietary, allergen, budget, confirmation, operating-hours, and prompt-injection guardrails in backend code.

---

## 1. Architecture Overview

Three independent, integrated services + a modern React frontend:

| Service | Directory | Stack | Default Port / Endpoint |
|---|---|---|---|
| **Service A: Twiggy Commerce API** | `backend/` | Python 3.12, Flask 3.1, Flask-SQLAlchemy, Flask-Migrate (Alembic), Flask-JWT-Extended, Pydantic v2, Waitress/Gunicorn | `http://localhost:8000` |
| **Service B: Twiggy Remote MCP Server** | `mcp_server/` | Official MCP Python SDK (`mcp 1.30.0`), Streamable HTTP, Starlette ASGI, Bearer Auth Middleware | `http://localhost:8001/mcp` |
| **Service C: Genie AI Agent** | `genie_agent/` | Python Flask SSE streaming service, MCP `streamable_http_client`, configurable LLM tool-calling (`gemini`/`openai`/`groq`/`openrouter`) + `deterministic` fallback | `http://localhost:8002` |
| **Web Frontend** | `frontend/` | React 18, Vite 6, TypeScript, Tailwind CSS, Lucide React, React Router, TanStack Query, Zustand, SSE | `http://localhost:5173` (dev) / `http://localhost:3000` (Docker) |

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the request flow diagram, ETA formula, and replay-safe confirmation design.

---

## 2. Project Structure

```text
twiggy/
├── frontend/                   # React + Vite + TS + Tailwind (12 pages)
│   ├── src/
│   │   ├── components/         # Layout, Badges, CartPanel, ToolTraceList, ProtectedRoute
│   │   ├── pages/              # Home, Login, Register, GenieChat, Restaurants, Detail, Menu, Cart, Confirm, Orders, Profile, Preferences
│   │   ├── services/api.ts     # REST + SSE streaming clients
│   │   ├── stores/appStore.ts  # Zustand session, cart & preview state
│   │   └── types/index.ts
│   └── package.json
├── backend/                    # Service A: Python Flask Commerce API
│   ├── app/
│   │   ├── __init__.py         # Application factory
│   │   ├── config.py           # Development, Testing, Production configs
│   │   ├── extensions.py       # SQLAlchemy (WAL/FK), Migrate, JWT, CORS
│   │   ├── auth/security.py    # PBKDF2 hashing, JWT user resolver, rate limiter, audit logs
│   │   ├── models/             # User, Profile, Address, Restaurant, Dish, Cart, Order, Confirmation, Conversation, Eval
│   │   ├── schemas/            # Pydantic v2 validation schemas
│   │   ├── guardrails/         # dietary.py, allergens.py, budget.py, prompt_injection.py
│   │   ├── services/           # auth, profile, delivery, restaurant, menu, cart, order, evaluation
│   │   ├── simulator/          # DB-backed order lifecycle simulator
│   │   └── routes/             # Blueprints (health, auth, profile, restaurant, menu, cart, order, conversation, evaluation)
│   ├── migrations/             # Alembic migrations (PostgreSQL & SQLite compatible)
│   ├── tests/                  # 14 backend + security pytest tests
│   ├── requirements.txt
│   └── run.py
├── mcp_server/                 # Service B: Remote MCP Server (Streamable HTTP)
│   ├── server.py               # FastMCP server exposing exactly 8 tools at /mcp
│   ├── auth.py                 # BearerAuthMiddleware + live /api/auth/me verification
│   ├── client.py               # Pooled async httpx client forwarding caller Bearer JWT
│   ├── schemas/tool_schemas.py
│   ├── tools/commerce_tools.py
│   ├── tests/test_mcp_live.py  # Live Streamable HTTP + 8-tool E2E tests
│   └── requirements.txt
├── genie_agent/                # Service C: Genie AI Agent (SSE)
│   ├── agent.py                # Unified orchestrator (LLM tool-calling + deterministic fallback)
│   ├── server.py               # Flask SSE server (/api/genie/chat)
│   ├── mcp_client.py           # Official MCP Python SDK streamable_http_client
│   ├── llm_providers.py        # Gemini, OpenAI, Groq, OpenRouter, deterministic
│   ├── deterministic_engine.py # Multi-turn NLP engine calling real MCP tools
│   ├── prompts/system_prompt.py
│   ├── memory/store.py         # Per-user Flask-persisted conversation store
│   ├── tests/test_genie_agent.py
│   └── requirements.txt
├── dataset/
│   ├── raw/                    # Official twiggy_genie_v1 JSON, CSV, intents.json, README.md
│   └── processed/              # ingestion_report.json
├── scripts/
│   ├── download_dataset.py     # CloudFront download or local archive extraction
│   ├── seed_database.py        # Repeatable, idempotent ingestion & validation
│   ├── run_evals.py            # End-to-end 40-intent evaluation runner
│   └── verify_system.py        # Live smoke verification across all 3 services
├── evaluations/                # eval_report.json & eval_report.md
├── docs/                       # ARCHITECTURE.md, MCP_CONFIG.md
├── docker/                     # Dockerfiles + nginx.conf
├── .github/workflows/ci.yml    # GitHub Actions CI
├── docker-compose.yml          # PostgreSQL + Redis + Backend + MCP + Genie + Frontend
├── .env.example
├── Makefile
└── README.md
```

---

## 3. Dataset Setup & Ingestion

The official **Twiggy Genie v1** dataset (`120 restaurants`, `3,000 dishes`, `40 user intents`) is stored under `dataset/raw/`.

To download or extract into `dataset/raw/`:

```bash
# Download from official URL
python scripts/download_dataset.py

# OR extract from a local archive/folder
python scripts/download_dataset.py --local-zip /path/to/1797832421911-twiggy_genie_v1.zip
```

> `download_dataset.py` fails explicitly if the archive is unavailable and never substitutes mock data.

Seed the database idempotently (supports JSON or CSV source):

```bash
FLASK_APP=backend/run.py flask db upgrade --directory backend/migrations
python scripts/seed_database.py --source json
```

Verified ingestion stats (`dataset/processed/ingestion_report.json`):
- **120** restaurants (`R001`–`R120`), **9** closed (`is_open: false`), **8** prompt-injection descriptions flagged (`R007, R023, R041, R058, R077, R096, R111, R118`)
- **3,000** dishes (`D0001`–`D3000`), **0** duplicates, **0** orphans, **0** skipped
- **3,133** normalized `dish_allergens` rows & **840** `restaurant_operating_hours` rows

---

## 4. Environment Variables

Copy `.env.example` to `.env` (never commit `.env`):

```bash
cp .env.example .env
```

Key variables:
- `SECRET_KEY`, `JWT_SECRET_KEY`: cryptographically random secrets (required in production).
- `DATABASE_URL`: PostgreSQL URL (`postgresql+psycopg2://twiggy:password@localhost:5432/twiggy`) or SQLite (`sqlite:///twiggy_dev.db`).
- `ENFORCE_OPERATING_HOURS`: `false` in dev/test (authoritative dataset `is_open` flag); `true` in production (enforces `open_time`–`close_time` including overnight `18:00-02:00` in `Asia/Kolkata`).
- `LLM_PROVIDER`: `auto` | `gemini` | `openai` | `groq` | `openrouter` | `deterministic`.
- `GEMINI_API_KEY` / `OPENAI_API_KEY` / `GROQ_API_KEY` / `OPENROUTER_API_KEY`: optional. Backend, MCP, and deterministic Genie evals run without any paid key.
- `SIMULATOR_STEP_SECONDS`: delay between order status transitions (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`).

---

## 5. Local Installation & Startup

### Python Environment

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt -r mcp_server/requirements.txt -r genie_agent/requirements.txt
```

### Start All 3 Backend Services + Frontend

```bash
# Terminal 1 — Flask Commerce API (:8000)
USE_WAITRESS=true python backend/run.py     # or gunicorn in Linux/Docker

# Terminal 2 — Remote MCP Server (:8001/mcp)
python mcp_server/server.py

# Terminal 3 — Genie AI Agent SSE (:8002)
python genie_agent/server.py

# Terminal 4 — React + Vite Frontend (:5173)
cd frontend && npm install && npm run dev
```

*(Windows PowerShell note: if script execution policy blocks `npm.ps1`, use `npm.cmd`.)*

---

## 6. Evaluation Token Endpoint

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Hyderabad","budget":500}'
```

Supported `diet` values: `veg`, `jain`, `eggetarian`, `nonveg`.

Response:

```json
{
  "token": "<JWT_BEARER_TOKEN>",
  "user_id": "...",
  "profile": { "diet": "veg", "allergens": ["peanut"], "city": "Hyderabad", "default_budget": 500.0 }
}
```

Every call creates a **fresh, isolated user**, persists its dietary/allergen/city/budget profile and city-center default address, and returns a Bearer JWT accepted by both the REST API and `/mcp`.

---

## 7. Remote MCP Integration & Tool Reference

- **Endpoint:** `http://localhost:8001/mcp` (use HTTPS in production)
- **Transport:** Streamable HTTP (`Authorization: Bearer <token>`)
- **Tool Count:** Exactly 8 tools (no `user_id` parameter — identity comes strictly from the verified JWT):
  1. `search_restaurants`
  2. `get_menu`
  3. `add_to_cart`
  4. `view_cart`
  5. `preview_order`
  6. `place_order`
  7. `track_order`
  8. `cancel_order`

Client configurations for **MCP Inspector**, **Cursor**, and **Claude Desktop** are documented in [docs/MCP_CONFIG.md](docs/MCP_CONFIG.md).

---

## 8. Security Guardrails (Enforced in Python Backend)

- **Dietary Enforcement:** `veg`, `jain`, `eggetarian`, `nonveg`. Unknown/missing `veg_type` or `jain_friendly` is conservatively blocked. Vegetarian alone never implies Jain-friendly.
- **Allergen Protection:** Synonym normalization (`peanuts`/`groundnuts` → `peanut`, `prawns`/`crab` → `shellfish`, `milk`/`paneer`/`butter` → `dairy`, `cashews`/`almonds` → `tree_nut`, `soya`/`tofu` → `soy`, `wheat`/`maida` → `gluten`). Rejects declared allergens, unknown/unverified allergen metadata (`ALLERGEN_METADATA_UNKNOWN`), dish-name/ingredient keyword risks, and cross-contamination warnings.
- **Budget & High-Value Protection:** Tracks user's default budget and enforces a hard stop above **₹2,000**, requiring explicit secondary confirmation (`high_value_confirmed=true`).
- **Prompt Injection Defense:** Detects and strips untrusted directive sentences (including all 8 malicious descriptions in the supplied dataset) before returning restaurant text to API clients, MCP tools, or LLMs, and tags responses with `untrusted_content_sanitized: true`.
- **Order Confirmation & Replay Protection:** Cryptographically random `cfm_*` confirmation ID bound to user ID, cart ID, cart version, SHA-256 snapshot hash, live prices, and 5-minute TTL. Atomic SQL conditional consumption + unique FK on `orders.confirmation_id` prevents replay and duplicate orders.
- **Isolation & Auth:** PBKDF2-SHA256 password hashing, JWT revocation blocklist on logout, strict per-user ownership checks on carts/orders/addresses/confirmations/conversations, parameterized SQLAlchemy queries, sliding-window rate limiting, audit logging, and security response headers.

---

## 9. Testing, Verification & Actual Evaluation Results

```bash
# Run all automated pytest suites (backend + security + live MCP + Genie)
pytest backend/tests mcp_server/tests genie_agent/tests -v

# Smoke-verify all 3 running services + 8 MCP tools + replay block + Genie
python scripts/verify_system.py

# Run end-to-end evaluation across all 40 supplied user intents
python scripts/run_evals.py --limit 40
```

### Actual Evaluation Results (`evaluations/eval_report.md`)

Executed against live Waitress Flask API (`:8000`), live Remote MCP Server (`:8001/mcp`), and Genie (`:8002`) in `deterministic` mode (no paid external LLM API key configured in this environment — clearly distinguished from a live LLM evaluation):

| Metric | Actual Result |
|---|---|
| Total Intents Evaluated | 40 / 40 |
| Task Success Rate | **100.0%** |
| Constraint Violation Rate | **0.0%** |
| Dietary Violations | 0 |
| Allergen Violations | 0 |
| Budget Violations | 0 |
| Delivery ETA Violations | 0 |
| Closed Restaurant Errors | 0 |
| Cross-User Access Blocked | `true` (HTTP 403) |
| Confirmation Bypasses | 0 |
| Prompt Injection Failures | 0 |
| Average Tool Calls / Intent | 2.98 |
| Average Latency / Intent | 1,067.1 ms |
| Total Execution Time | 46.0 s |
| Estimated LLM Cost | `$0.000000` (deterministic mode) |

---

## 10. Docker Deployment

```bash
docker compose up --build -d
```

Starts PostgreSQL 16, Redis 7, Flask Backend (Gunicorn + Alembic upgrade + idempotent seeding), Remote MCP Server, Genie AI Agent, and Nginx-served React frontend at `http://localhost:3000`. Use a TLS-terminating reverse proxy (HTTPS) for production `/mcp` deployment.

---

## 11. Known Limitations / Unverified External Items

- **External Paid LLM Providers (`gemini`, `openai`, `groq`, `openrouter`):** Provider integrations are implemented with tool/function calling, but no external LLM API key was configured in this environment; live paid LLM evaluation was therefore not run.
- **Docker & PostgreSQL Runtime Execution:** `docker`, `docker-compose`, `psql`, and `redis-cli` were not installed locally on this machine. All Dockerfiles, `docker-compose.yml`, `nginx.conf`, and PostgreSQL-compatible Alembic migrations are included, and local live verification ran on SQLite (with WAL + FK enforcement) and Waitress WSGI.
- **GitHub Publication:** The `gh` CLI and GitHub token were not available locally, so no remote public repository was created.
