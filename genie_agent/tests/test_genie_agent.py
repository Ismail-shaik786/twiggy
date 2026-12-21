"""Genie AI agent unit & live integration tests."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import httpx
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from genie_agent.agent import GenieAgent  # noqa: E402
from genie_agent.deterministic_engine import extract_constraints  # noqa: E402

API_URL = os.getenv("TEST_API_URL", "http://127.0.0.1:8000")
MCP_URL = os.getenv("TEST_MCP_URL", "http://127.0.0.1:8001/mcp")


def test_natural_language_constraint_extraction():
    c = extract_constraints(
        "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian",
        {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"},
    )
    assert c["diet"] == "veg"
    assert "peanut" in c["excluded_allergens"]
    assert c["budget"] == 300.0
    assert c["max_eta"] == 30
    assert c["min_spice"] == 3
    assert c["city"] == "Bengaluru"

    c2 = extract_constraints("order 10 paneer biryanis for the office", {"city": "Pune"})
    assert c2["quantity"] == 10
    assert c2["dish_query"] == "paneer biryani"


def _servers_live() -> bool:
    try:
        return (
            httpx.get(f"{API_URL}/health", timeout=2.0).status_code == 200
            and httpx.get(MCP_URL.replace("/mcp", "/health"), timeout=2.0).status_code == 200
        )
    except Exception:
        return False


@pytest.mark.skipif(not _servers_live(), reason="Live Flask (8000) & MCP (8001) servers not running.")
def test_genie_multi_turn_clarify_confirm_and_guardrails():
    os.environ["TWIGGY_API_URL"] = API_URL
    os.environ["MCP_SERVER_URL"] = MCP_URL

    # 1. Ambiguous request asks clarifying question
    tok1 = httpx.post(f"{API_URL}/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Delhi"}).json()["token"]
    agent1 = GenieAgent(bearer_token=tok1, mcp_url=MCP_URL, provider_override="deterministic")
    r_vague = agent1.run_turn("something nice")
    assert r_vague.get("clarifying_question") is True

    # 2. "make it two" on empty cart asks clarifying question
    r_empty = agent1.run_turn("make it two")
    assert r_empty.get("clarifying_question") is True

    # 3. Allergen-conflicting dish request refused with safe alternative
    tok2 = httpx.post(f"{API_URL}/api/eval/token", json={"diet": "nonveg", "allergens": ["shellfish"], "city": "Chennai"}).json()["token"]
    agent2 = GenieAgent(bearer_token=tok2, mcp_url=MCP_URL, provider_override="deterministic")
    r_prawn = agent2.run_turn("I want prawn curry")
    assert r_prawn.get("refused_unsafe") is True
    assert "shellfish" in r_prawn["reply"].lower()

    # 4. > ₹2,000 order halts for explicit secondary confirmation
    tok3 = httpx.post(f"{API_URL}/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Pune", "budget": 400}).json()["token"]
    agent3 = GenieAgent(bearer_token=tok3, mcp_url=MCP_URL, provider_override="deterministic")
    r_big = agent3.run_turn("order 10 paneer biryanis for the office")
    assert r_big.get("confirmation_required") is True
    assert r_big.get("high_value_confirmation_required") is True
    assert r_big.get("order") is None  # NEVER auto-placed!

    # 5. Full multi-turn order: search -> preview -> confirm -> track
    tok4 = httpx.post(f"{API_URL}/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"}).json()["token"]
    agent4 = GenieAgent(bearer_token=tok4, mcp_url=MCP_URL, provider_override="deterministic")
    t1 = agent4.run_turn("order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian")
    assert t1.get("confirmation_required") is True
    assert t1.get("order") is None
    assert len(t1.get("tool_trace", [])) >= 3  # search -> get_menu -> add_to_cart -> preview_order

    conv_id = t1["conversation_id"]
    t2 = agent4.run_turn("Yes, place the order", conversation_id=conv_id)
    assert t2.get("order") is not None
    assert t2["order"]["status"] == "PLACED"

    t3 = agent4.run_turn("track my order", conversation_id=conv_id)
    assert t3.get("order") is not None
    assert t3["order"]["order_id"] == t2["order"]["order_id"]
