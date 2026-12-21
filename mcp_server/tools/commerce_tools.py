"""Implementations of the 8 mandatory Twiggy MCP tools.

All tools call the Flask Commerce API with the caller's verified Bearer token.
None of these tools accept a user_id argument — identity comes strictly from the JWT.
"""

from __future__ import annotations

from typing import Any

from mcp_server.client import CommerceAPIError, api_request


async def tool_search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    diet: str | None = None,
    budget: float | None = None,
    minimum_rating: float | None = None,
    maximum_eta: int | None = None,
    spice_level: int | None = None,
    excluded_allergens: list[str] | None = None,
    limit: int = 10,
    query: str | None = None,
    min_spice_level: int | None = None,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "city": city,
        "cuisine": cuisine,
        "q": query,
        "diet": diet,
        "budget": budget,
        "minimum_rating": minimum_rating,
        "maximum_eta": maximum_eta,
        "spice_level": spice_level,
        "min_spice_level": min_spice_level,
        "limit": max(1, min(50, int(limit))),
    }
    if excluded_allergens:
        params["excluded_allergens"] = ",".join(excluded_allergens)
    try:
        res = await api_request("GET", "/api/restaurants", params=params)
        return {"ok": True, **res}
    except CommerceAPIError as exc:
        return exc.to_dict()


async def tool_get_menu(
    restaurant_id: str,
    diet: str | None = None,
    excluded_allergens: list[str] | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    spice_level: int | None = None,
    min_spice_level: int | None = None,
    max_spice_level: int | None = None,
    query: str | None = None,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "diet": diet,
        "min_price": min_price,
        "max_price": max_price,
        "spice_level": spice_level,
        "min_spice_level": min_spice_level,
        "max_spice_level": max_spice_level,
        "q": query,
    }
    if excluded_allergens:
        params["excluded_allergens"] = ",".join(excluded_allergens)
    try:
        res = await api_request("GET", f"/api/restaurants/{restaurant_id}/menu", params=params)
        return {"ok": True, **res}
    except CommerceAPIError as exc:
        return exc.to_dict()


async def tool_add_to_cart(
    dish_id: str,
    quantity: int = 1,
    replace_cart: bool = False,
) -> dict[str, Any]:
    try:
        res = await api_request(
            "POST",
            "/api/cart/items",
            json_body={
                "dish_id": dish_id,
                "quantity": int(quantity),
                "replace_cart": bool(replace_cart),
            },
        )
        added_item = next((i for i in res.get("items", []) if i.get("dish_id") == dish_id), None)
        return {
            "ok": True,
            "item": added_item,
            "cart": res,
            "subtotal": res.get("subtotal", 0.0),
            "validation_status": res.get("validation_status", "valid"),
        }
    except CommerceAPIError as exc:
        return exc.to_dict()


async def tool_view_cart() -> dict[str, Any]:
    try:
        res = await api_request("GET", "/api/cart")
        return {"ok": True, **res}
    except CommerceAPIError as exc:
        return exc.to_dict()


async def tool_preview_order(address_id: str | None = None) -> dict[str, Any]:
    body = {"address_id": address_id} if address_id else {}
    try:
        res = await api_request("POST", "/api/orders/preview", json_body=body)
        return {"ok": True, **res}
    except CommerceAPIError as exc:
        return exc.to_dict()


async def tool_place_order(
    confirmation_id: str,
    high_value_confirmed: bool = False,
) -> dict[str, Any]:
    try:
        res = await api_request(
            "POST",
            "/api/orders",
            json_body={
                "confirmation_id": confirmation_id,
                "high_value_confirmed": bool(high_value_confirmed),
            },
        )
        return {"ok": True, **res}
    except CommerceAPIError as exc:
        return exc.to_dict()


async def tool_track_order(order_id: str) -> dict[str, Any]:
    try:
        res = await api_request("GET", f"/api/orders/{order_id}")
        return {"ok": True, **res}
    except CommerceAPIError as exc:
        return exc.to_dict()


async def tool_cancel_order(order_id: str, reason: str = "Cancelled by customer") -> dict[str, Any]:
    try:
        res = await api_request(
            "POST",
            f"/api/orders/{order_id}/cancel",
            json_body={"reason": reason},
        )
        return {"ok": True, **res}
    except CommerceAPIError as exc:
        return exc.to_dict()
