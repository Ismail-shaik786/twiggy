# Twiggy + Genie System Architecture

## Overview

Twiggy + Genie is a three-service AI-powered food commerce platform built with strict separation of concerns and backend-enforced safety guardrails:

1. **Service A — Twiggy Commerce API (`backend/`, Python Flask, port `8000`)**
   - Single source of truth for authentication, profiles, restaurants, menus, delivery ETAs, operating hours, carts, orders, confirmations, audit logs, and order lifecycle simulation.
   - Enforces all dietary (`veg`, `jain`, `eggetarian`, `nonveg`), allergen (normalization, synonyms, unknown metadata blocking, name heuristic, cross-contamination), budget (₹2,000 high-value hard stop), and prompt-injection guardrails in Python backend code.
   - Owns PostgreSQL/SQLite persistence via SQLAlchemy 2.x + Alembic/Flask-Migrate.

2. **Service B — Twiggy Remote MCP Server (`mcp_server/`, Official MCP Python SDK, port `8001`, endpoint `/mcp`)**
   - Streamable HTTP transport (`stateless_http=True`, `json_response=True`).
   - Enforces `Authorization: Bearer <token>` on every `/mcp` request via ASGI middleware verifying live against `/api/auth/me`.
   - Exposes **exact 8 tools**: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
   - Zero `user_id` tool parameters; forwards the caller's verified Bearer token to Service A.

3. **Service C — Genie AI Agent (`genie_agent/`, Python Flask SSE, port `8002`)**
   - Streams tool execution traces, live cart updates, confirmation cards, and assistant responses over Server-Sent Events (`POST /api/genie/chat`).
   - Communicates exclusively with Twiggy via Service B's Remote MCP Streamable HTTP endpoint (`/mcp`) using the official MCP Python SDK client (`streamablehttp_client`).
   - Supports configurable LLM providers (`gemini`, `openai`, `groq`, `openrouter`) and a transparent `deterministic` NLP fallback when no external LLM API key is set.

4. **Web Frontend (`frontend/`, React 18 + Vite + TypeScript + Tailwind CSS, port `5173` dev / `3000` Docker)**
   - 12 responsive pages styled in a warm food-commerce palette with live cart synchronization and SSE order tracking.

## Request Flow

```mermaid
flowchart LR
  User["Web User (React)"] -->|JWT + SSE| Genie["Genie AI Agent (:8002)"]
  Ext["Claude Desktop / Cursor / MCP Inspector"] -->|Bearer JWT + Streamable HTTP| MCP["Remote MCP Server (:8001/mcp)"]
  Genie -->|Bearer JWT + Streamable HTTP| MCP
  User -->|REST JWT| API["Flask Commerce API (:8000)"]
  MCP -->|Forwarded Bearer JWT| API
  API --> DB[("PostgreSQL / SQLite")]
  API --> Sim["Order Lifecycle Simulator"]
```

## Delivery ETA Formula

```text
straight_km = haversine(restaurant.lat, restaurant.lng, address.lat, address.lng)
road_km     = straight_km × ROAD_DISTANCE_FACTOR (default 1.3)
travel_min  = ceil((road_km / AVERAGE_TRAVEL_SPEED_KMH) × 60) + PICKUP_BUFFER_MINUTES (default 25 km/h, +3m)
ETA_minutes = dish.prep_minutes + travel_min
```

When coordinates are missing, `eta_status = "unavailable"` is returned honestly instead of fabricating a delivery time. When the city-center default address is used (e.g., evaluation token users), `eta_status = "estimated_city_center"` is explicitly flagged as non-guaranteed.

## Order Confirmation & Replay Protection

1. `preview_order` creates a cryptographically random `cfm_<token_urlsafe(32)>` row in `order_confirmations` bound to:
   - `user_id`
   - `cart_id`, `cart_version`
   - SHA-256 `cart_snapshot_hash`
   - `total_amount`
   - `requires_high_value_confirm` (`total > ₹2,000`)
   - `expires_at` (`now + 300s`)
2. `place_order` validates ownership, expiry, unconsumed status, high-value confirmation flag, cart version, snapshot hash, live dish prices, live restaurant operating status, dish availability, diet, and allergens.
3. Consumption executes an atomic conditional SQL `UPDATE order_confirmations SET consumed_at = :now WHERE confirmation_id = :cid AND user_id = :uid AND consumed_at IS NULL`, backed by a `UNIQUE` foreign key constraint on `orders.confirmation_id`.
