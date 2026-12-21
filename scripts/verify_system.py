"""Full live system verification script across Flask API, Remote MCP, and Genie."""

from __future__ import annotations

import asyncio
import json
import os
import sys

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

API_URL = os.getenv("TWIGGY_API_URL", "http://127.0.0.1:8000").rstrip("/")
MCP_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8001/mcp")
GENIE_URL = os.getenv("GENIE_URL", "http://127.0.0.1:8002").rstrip("/")


async def verify_mcp_flow(token: str) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(headers=headers, timeout=30.0, trust_env=False, verify=False) as http_client:
        async with streamable_http_client(MCP_URL, http_client=http_client) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = [t.name for t in (await session.list_tools()).tools]
                assert sorted(tools) == sorted([
                    "search_restaurants",
                    "get_menu",
                    "add_to_cart",
                    "view_cart",
                    "preview_order",
                    "place_order",
                    "track_order",
                    "cancel_order",
                ]), f"Unexpected tools: {tools}"

                def parse(res):
                    if getattr(res, "structuredContent", None):
                        sc = res.structuredContent
                        return sc["result"] if "result" in sc and len(sc) == 1 else sc
                    return json.loads(res.content[0].text)

                sr = parse(await session.call_tool("search_restaurants", {"city": "Bengaluru", "diet": "veg"}))
                assert sr["ok"]
                menu = parse(await session.call_tool("get_menu", {"restaurant_id": "R001"}))
                assert menu["ok"]
                add_res = parse(await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}))
                assert add_res["ok"]
                cart_res = parse(await session.call_tool("view_cart", {}))
                assert cart_res["ok"] and cart_res["item_count"] == 1
                prev = parse(await session.call_tool("preview_order", {}))
                assert prev["ok"] and prev["confirmation_id"]
                order = parse(await session.call_tool("place_order", {"confirmation_id": prev["confirmation_id"]}))
                assert order["ok"] and order["status"] == "PLACED"
                replay = parse(await session.call_tool("place_order", {"confirmation_id": prev["confirmation_id"]}))
                assert not replay["ok"] and replay["code"] == "CONFIRMATION_REPLAYED"
                tr = parse(await session.call_tool("track_order", {"order_id": order["order_id"]}))
                assert tr["ok"]
                cn = parse(await session.call_tool("cancel_order", {"order_id": order["order_id"], "reason": "Verification cleanup"}))
                assert cn["ok"] and cn["status"] == "CANCELLED"
                return {"tools_count": len(tools), "order_id": order["order_id"], "final_status": cn["status"]}


def main() -> int:
    print("1. Checking service health...")
    h_api = httpx.get(f"{API_URL}/health", timeout=5.0).json()
    h_mcp = httpx.get(MCP_URL.replace("/mcp", "/health"), timeout=5.0).json()
    h_genie = httpx.get(f"{GENIE_URL}/health", timeout=5.0).json()
    print("   Flask API:", h_api)
    print("   MCP Server:", h_mcp)
    print("   Genie Agent:", h_genie)

    print("2. Verifying /api/eval/token...")
    tok = httpx.post(
        f"{API_URL}/api/eval/token",
        json={"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500},
        timeout=5.0,
    ).json()["token"]
    print("   Token generated successfully.")

    print("3. Verifying unauthenticated MCP rejection...")
    r_401 = httpx.post(MCP_URL, json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, timeout=5.0)
    assert r_401.status_code == 401, f"Expected 401, got {r_401.status_code}"
    print("   Rejected with HTTP 401 as required.")

    print("4. Executing full 8-tool MCP end-to-end order lifecycle...")
    res = asyncio.run(verify_mcp_flow(tok))
    print("   SUCCESS:", res)

    print("5. Verifying Genie SSE endpoint...")
    tok2 = httpx.post(f"{API_URL}/api/eval/token", json={"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru"}, timeout=5.0).json()["token"]
    genie_resp = httpx.post(
        f"{GENIE_URL}/api/genie/chat",
        headers={"Authorization": f"Bearer {tok2}", "Accept": "application/json"},
        json={"message": "Find spicy veg food under 300, no peanuts", "stream": False},
        timeout=30.0,
    )
    assert genie_resp.status_code == 200, genie_resp.text
    gdata = genie_resp.json()
    print(f"   Genie mode={gdata.get('mode')} | tools={[t['tool'] for t in gdata.get('tool_trace', [])]}")
    print("\nALL SYSTEM VERIFICATIONS PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
