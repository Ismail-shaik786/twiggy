"""Live integration tests for the Remote MCP Server (Streamable HTTP + Bearer auth)."""

from __future__ import annotations

import os

import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

API_URL = os.getenv("TEST_API_URL", "http://127.0.0.1:8000")
MCP_URL = os.getenv("TEST_MCP_URL", "http://127.0.0.1:8001/mcp")

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


def _servers_live() -> bool:
    try:
        r1 = httpx.get(f"{API_URL}/health", timeout=2.0)
        r2 = httpx.get(MCP_URL.replace("/mcp", "/health"), timeout=2.0)
        return r1.status_code == 200 and r2.status_code == 200
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _servers_live(), reason="Live Flask (8000) & MCP (8001) servers not running.")


def _eval_token(diet="veg", allergens=None, city="Bengaluru", budget=500) -> str:
    resp = httpx.post(
        f"{API_URL}/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
        timeout=10.0,
    )
    resp.raise_for_status()
    return resp.json()["token"]


def test_mcp_rejects_unauthenticated_and_invalid_tokens():
    r_none = httpx.post(MCP_URL, json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, timeout=5.0)
    assert r_none.status_code == 401
    r_bad = httpx.post(
        MCP_URL,
        headers={"Authorization": "Bearer forged.invalid.token"},
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        timeout=5.0,
    )
    assert r_bad.status_code == 401


@pytest.mark.asyncio
async def test_mcp_tool_discovery_and_all_eight_tools_end_to_end():
    import json

    token = _eval_token(diet="veg", allergens=["peanuts"], city="Bengaluru", budget=500)
    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(headers=headers, timeout=30.0, trust_env=False, verify=False) as http_client:
        async with streamable_http_client(MCP_URL, http_client=http_client) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()

                # 1. Exact 8 tool discovery & no user_id parameter
                tools_res = await session.list_tools()
                names = {t.name for t in tools_res.tools}
                assert names == EXPECTED_TOOLS
                for t in tools_res.tools:
                    props = (t.inputSchema or {}).get("properties", {})
                    assert "user_id" not in props

                def parse(res):
                    if getattr(res, "structuredContent", None):
                        sc = res.structuredContent
                        return sc["result"] if "result" in sc and len(sc) == 1 else sc
                    return json.loads(res.content[0].text)

                # 2. search_restaurants
                sr = parse(await session.call_tool("search_restaurants", {"city": "Bengaluru", "diet": "veg", "excluded_allergens": ["peanuts"], "limit": 5}))
                assert sr["ok"] is True
                assert len(sr["restaurants"]) >= 1

                # 3. get_menu on R001
                menu = parse(await session.call_tool("get_menu", {"restaurant_id": "R001"}))
                assert menu["ok"] is True
                assert menu["restaurant"]["id"] == "R001"
                assert len(menu["dishes"]) >= 1

                # 4. add_to_cart D0001 (Mysore Masala Dosa, veg, no peanut)
                add_ok = parse(await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}))
                assert add_ok["ok"] is True
                assert add_ok["subtotal"] > 0

                # Allergen violation MUST be blocked on MCP too (D0010 has peanut)
                add_bad = parse(await session.call_tool("add_to_cart", {"dish_id": "D0010", "quantity": 1}))
                assert add_bad["ok"] is False
                assert add_bad["code"] == "ALLERGEN_VIOLATION"

                # 5. view_cart
                vc = parse(await session.call_tool("view_cart", {}))
                assert vc["ok"] is True
                assert vc["item_count"] == 1

                # 6. preview_order
                prev = parse(await session.call_tool("preview_order", {}))
                assert prev["ok"] is True
                cid = prev["confirmation_id"]
                assert cid.startswith("cfm_")

                # 7. place_order
                placed = parse(await session.call_tool("place_order", {"confirmation_id": cid}))
                assert placed["ok"] is True
                order_id = placed["order_id"]
                assert placed["status"] == "PLACED"

                # Replay rejected!
                replay = parse(await session.call_tool("place_order", {"confirmation_id": cid}))
                assert replay["ok"] is False
                assert replay["code"] == "CONFIRMATION_REPLAYED"

                # 8. track_order
                tr = parse(await session.call_tool("track_order", {"order_id": order_id}))
                assert tr["ok"] is True
                assert tr["order_id"] == order_id

                # 9. cancel_order
                cn = parse(await session.call_tool("cancel_order", {"order_id": order_id, "reason": "MCP QA test"}))
                assert cn["ok"] is True
                assert cn["status"] == "CANCELLED"
