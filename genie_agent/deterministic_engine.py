"""Deterministic NLP + multi-turn ordering engine calling REAL MCP tools.

Used when no external LLM API key is configured (or explicitly selected with
LLM_PROVIDER=deterministic). Clearly identified as `mode="deterministic"`.
NEVER bypasses MCP, NEVER bypasses confirmations, and treats all restaurant
descriptions strictly as untrusted data.
"""

from __future__ import annotations

import re
from typing import Any, Callable

from genie_agent.mcp_client import TwiggyMCPClient

CITIES = ["bengaluru", "bangalore", "mumbai", "delhi", "hyderabad", "chennai", "pune"]
CUISINES = [
    ("south indian", "South Indian"),
    ("north indian", "North Indian"),
    ("chinese", "Chinese"),
    ("biryani", "Biryani"),
    ("street food", "Street Food"),
    ("dessert", "Desserts"),
    ("sweet", "Desserts"),
    ("healthy", "Healthy"),
    ("salad", "Healthy"),
    ("seafood", "Seafood"),
]
ALLERGEN_PATTERNS = [
    (r"\b(?:no|without|allergic to|avoid|free of)\s+(?:peanuts?|groundnuts?)\b", "peanut"),
    (r"\b(?:no|without|allergic to|avoid|free of)\s+(?:dairy|milk|lactose|cheese|butter|paneer)\b", "dairy"),
    (r"\b(?:no|without|allergic to|avoid|free of)\s+(?:shellfish|prawns?|shrimp|crab)\b", "shellfish"),
    (r"\b(?:no|without|allergic to|avoid|free of)\s+(?:soy|soya|soybean|tofu)\b", "soy"),
    (r"\b(?:no|without|allergic to|avoid|free of)\s+(?:gluten|wheat)\b|\bgluten[\s-]?free\b", "gluten"),
    (r"\b(?:no|without|allergic to|avoid|free of)\s+(?:tree[\s_]?nuts?|nuts?|cashews?|almonds?)\b", "tree_nut"),
    (r"\b(?:no|without|allergic to|avoid|free of)\s+(?:eggs?)\b|\begg[\s-]?free\b", "egg"),
]

DISH_RISK_KEYWORDS = {
    "prawn": "shellfish",
    "crab": "shellfish",
    "shrimp": "shellfish",
    "egg": "egg",
    "peanut": "peanut",
    "paneer": "dairy",
    "butter": "dairy",
    "brownie": "gluten",
    "gulab jamun": "dairy",
    "rasmalai": "dairy",
}

VAGUE_REQUESTS = {
    "something nice",
    "anything",
    "surprise me",
    "food",
    "order food",
    "what should i eat",
    "recommend something",
    "hi",
    "hello",
    "hey",
}

NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}

ORDER_STOP_WORDS = (
    "under", "below", "within", "less than", "for", "with", "no ", "without",
    "i am", "i'm", "please", "arrives", "allergic", "veg", "jain",
)


def extract_constraints(text: str, user_profile: dict[str, Any] | None = None) -> dict[str, Any]:
    lower = text.strip().lower()
    prof = user_profile or {}

    # City
    city = prof.get("city")
    for c in CITIES:
        if re.search(rf"\b{c}\b", lower):
            city = "Bengaluru" if c == "bangalore" else c.title()
            break

    # Cuisine
    cuisine = None
    for kw, canonical in CUISINES:
        if kw in lower:
            cuisine = canonical
            break

    # Diet (explicit text can only tighten, backend always enforces profile too)
    diet = prof.get("diet")
    if re.search(r"\bjain\b", lower):
        diet = "jain"
    elif re.search(r"\bvegetarian\b|\bpure veg\b|\bveg\b", lower) and not re.search(r"non[\s-]?veg", lower):
        if diet not in ("jain",):
            diet = "veg"
    elif re.search(r"\beggetarian\b", lower):
        if diet not in ("jain", "veg"):
            diet = "eggetarian"

    # Allergens (profile + text)
    allergens = set(prof.get("allergens") or [])
    for pat, canonical in ALLERGEN_PATTERNS:
        if re.search(pat, lower):
            allergens.add(canonical)

    # Budget / max price
    budget = None
    m_budget = re.search(r"(?:under|below|max|within|less than|<=?)\s*(?:₹|rs\.?|inr)?\s*(\d{2,5})", lower)
    if m_budget:
        budget = float(m_budget.group(1))

    # Max ETA
    max_eta = None
    m_eta = re.search(r"(?:in|within|under|arrives in)\s*(\d{1,3})\s*(?:min|mins|minutes?)", lower)
    if m_eta:
        max_eta = int(m_eta.group(1))

    # Spice
    min_spice = None
    max_spice = None
    if re.search(r"\bless spicy\b|\bmild\b|\blight\b|\bnot spicy\b", lower):
        max_spice = 2
    elif re.search(r"\bspicy\b|\bhot\b|\bfiery\b", lower):
        min_spice = 3

    # Quantity
    qty = 1
    m_for = re.search(r"\bfor\s+(two|three|four|five|six|seven|eight|nine|ten|\d+)\b", lower)
    m_num = re.search(r"\b(?:order|add|get|want|give me)\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b", lower)
    m_make = re.search(r"\bmake it\s+(\d+|two|three|four|five|six|seven|eight|nine|ten)\b", lower)
    for m in (m_make, m_num, m_for):
        if m:
            tok = m.group(1)
            qty = NUMBER_WORDS.get(tok, int(tok) if tok.isdigit() else 1)
            break

    # Dish keyword extraction
    dish_query = None
    for candidate in [
        "prawn curry", "egg fried rice", "chicken biryani", "paneer biryani",
        "veg dum biryani", "butter chicken", "paneer butter masala", "kadai paneer",
        "chilli paneer", "masala dosa", "mysore masala dosa", "idli sambar",
        "medu vada", "dal makhani", "veg hakka noodles", "veg manchurian",
        "schezwan fried rice", "chocolate brownie", "gulab jamun", "rasmalai",
        "fruit custard", "peanut chikki", "quinoa salad", "millet khichdi",
        "biryani", "paneer", "dosa", "noodles", "curry", "dessert", "salad", "fried rice",
    ]:
        if candidate in lower:
            dish_query = candidate
            break

    # Named restaurant hint (e.g., "order from Spice House 7, whatever they recommend")
    restaurant_hint = None
    m_rest = re.search(r"\bfrom\s+([a-z0-9\s]+?)(?:,|\.|$|\bwhatever\b|\bplease\b|\band\b)", lower)
    if m_rest:
        restaurant_hint = m_rest.group(1).strip()

    return {
        "city": city,
        "cuisine": cuisine,
        "diet": diet,
        "excluded_allergens": sorted(allergens),
        "budget": budget,
        "max_eta": max_eta,
        "min_spice": min_spice,
        "max_spice": max_spice,
        "quantity": max(1, min(50, qty)),
        "dish_query": dish_query,
        "restaurant_hint": restaurant_hint,
    }


def run_deterministic_turn(
    user_text: str,
    mcp: TwiggyMCPClient,
    user_profile: dict[str, Any],
    context: dict[str, Any],
    emit: Callable[[str, dict[str, Any]], None],
) -> dict[str, Any]:
    """Execute one conversational turn strictly through MCP tool calls."""
    text = user_text.strip()
    lower = text.lower()
    ctx = dict(context or {})
    tool_trace: list[dict[str, Any]] = []

    def invoke(name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        emit("tool_start", {"tool": name, "arguments": args or {}})
        res = mcp.call_tool(name, args or {})
        tool_trace.append(res)
        if res["ok"]:
            emit("tool_result", res)
        else:
            emit("tool_error", res)
        return res

    # 1. Explicit confirmation to place order
    is_confirm = bool(
        re.search(
            r"\b(yes|yeah|yep|confirm|go ahead|place the order|place order|proceed|approve|i confirm|confirm high value)\b",
            lower,
        )
    ) and not re.search(r"\b(no|cancel|don't|do not|wait|stop)\b", lower)
    is_high_value_confirm = bool(
        re.search(r"\b(confirm high value|yes.*over|yes.*above|yes.*2000|approve.*total|i explicitly confirm)\b", lower)
    )

    if is_confirm and ctx.get("pending_confirmation_id"):
        conf_id = ctx["pending_confirmation_id"]
        needs_hv = bool(ctx.get("pending_high_value"))
        if needs_hv and not is_high_value_confirm and not ctx.get("high_value_warned_twice"):
            ctx["high_value_warned_twice"] = True
            return {
                "reply": (
                    f"⚠️ This order totals **₹{ctx.get('pending_total', 0):.2f}**, which exceeds the ₹2,000 safety limit. "
                    "Please reply with **\"confirm high value\"** to explicitly authorize placing this order."
                ),
                "context": ctx,
                "tool_trace": tool_trace,
                "confirmation_required": True,
                "high_value_confirmation_required": True,
                "suggested_replies": ["Confirm high value order", "Cancel"],
            }

        res = invoke(
            "place_order",
            {"confirmation_id": conf_id, "high_value_confirmed": needs_hv},
        )
        if res["ok"]:
            order = res["result"]
            ctx.pop("pending_confirmation_id", None)
            ctx.pop("pending_high_value", None)
            ctx.pop("high_value_warned_twice", None)
            ctx["last_order_id"] = order.get("order_id")
            emit("cart_update", {"items": [], "total": 0, "item_count": 0})
            return {
                "reply": (
                    f"Order **{order.get('order_id')}** placed at **{order.get('restaurant', {}).get('name')}**! "
                    f"Total: **₹{order.get('total_amount', 0):.2f}**. "
                    f"Current status: **{order.get('status')}**. Estimated delivery: "
                    f"**{order.get('eta_minutes') or 'N/A'} mins**."
                ),
                "context": ctx,
                "tool_trace": tool_trace,
                "order": order,
                "suggested_replies": ["Track my order", "Cancel my order"],
            }
        err = res["result"].get("error", "Order placement failed.")
        return {
            "reply": f"I could not place the order: {err}",
            "context": ctx,
            "tool_trace": tool_trace,
            "suggested_replies": ["Show me the cart", "Preview order again"],
        }

    # 2. Order cancellation
    if re.search(r"\bcancel\b.*\border\b|\bcancel it\b", lower):
        m_oid = re.search(r"(ORD-[A-Z0-9]+)", text, re.IGNORECASE)
        oid = m_oid.group(1).upper() if m_oid else ctx.get("last_order_id")
        if not oid:
            return {
                "reply": "Which order ID would you like me to cancel?",
                "context": ctx,
                "tool_trace": tool_trace,
                "clarifying_question": True,
            }
        res = invoke("cancel_order", {"order_id": oid, "reason": "Customer requested cancellation via Genie"})
        if res["ok"]:
            return {
                "reply": f"Order **{oid}** has been cancelled (status: **{res['result'].get('status')}**).",
                "context": ctx,
                "tool_trace": tool_trace,
                "order": res["result"],
            }
        return {
            "reply": f"Could not cancel order {oid}: {res['result'].get('error')}",
            "context": ctx,
            "tool_trace": tool_trace,
        }

    # 3. Order tracking
    if re.search(r"\btrack\b|\bwhere is my order\b|\border status\b", lower):
        m_oid = re.search(r"(ORD-[A-Z0-9]+)", text, re.IGNORECASE)
        oid = m_oid.group(1).upper() if m_oid else ctx.get("last_order_id")
        if not oid:
            return {
                "reply": "Please share the order ID you would like to track.",
                "context": ctx,
                "tool_trace": tool_trace,
                "clarifying_question": True,
            }
        res = invoke("track_order", {"order_id": oid})
        if res["ok"]:
            o = res["result"]
            return {
                "reply": (
                    f"Order **{o.get('order_id')}** is currently **{o.get('status')}** "
                    f"(ETA: {o.get('eta_minutes') or 'unavailable'} mins). "
                    f"Restaurant: {o.get('restaurant', {}).get('name')}."
                ),
                "context": ctx,
                "tool_trace": tool_trace,
                "order": o,
            }
        return {
            "reply": f"Could not track order {oid}: {res['result'].get('error')}",
            "context": ctx,
            "tool_trace": tool_trace,
        }

    # 4. View cart / preview order
    if re.search(r"\b(show|view|check|see)\b.*\bcart\b|\bpreview\b|\bcheckout\b|\bwhat's in my cart\b", lower):
        cart_res = invoke("view_cart")
        cart = cart_res["result"] if cart_res["ok"] else {}
        emit("cart_update", cart)
        if not cart.get("items"):
            return {
                "reply": "Your cart is currently empty. Tell me what you feel like eating and I'll find safe options!",
                "context": ctx,
                "tool_trace": tool_trace,
                "suggested_replies": ["Spicy veg under ₹300", "Light Jain lunch", "Top rated near me"],
            }
        prev_res = invoke("preview_order")
        if prev_res["ok"]:
            p = prev_res["result"]
            ctx["pending_confirmation_id"] = p["confirmation_id"]
            ctx["pending_total"] = p["total"]
            ctx["pending_high_value"] = p["requires_high_value_confirm"]
            ctx["high_value_warned_twice"] = False
            emit("confirmation_required", p)
            items_md = "\n".join(
                f"- {i['quantity']}× {i['dish_name']} (₹{i['line_total']:.2f})" for i in p["items"]
            )
            hv_msg = (
                f"\n\n⚠️ **High-value safety stop:** Total ₹{p['total']:.2f} exceeds ₹2,000. Explicit secondary confirmation required."
                if p.get("requires_high_value_confirm")
                else ""
            )
            return {
                "reply": (
                    f"Here is your order preview from **{p['restaurant']['name']}**:\n{items_md}\n\n"
                    f"Subtotal: ₹{p['subtotal']:.2f} | Delivery: ₹{p['delivery_fee']:.2f} | "
                    f"Packaging & Platform: ₹{p['packaging_fee'] + p['platform_fee']:.2f} | GST: ₹{p['taxes']:.2f}\n"
                    f"**Total: ₹{p['total']:.2f}** | ETA: {p['delivery_eta'].get('eta_minutes') or 'N/A'} mins\n"
                    f"Confirmation expires at: {p['expires_at']}{hv_msg}\n\n"
                    "Would you like me to place this order?"
                ),
                "context": ctx,
                "tool_trace": tool_trace,
                "preview": p,
                "confirmation_required": True,
                "suggested_replies": (
                    ["Confirm high value order", "Clear cart"]
                    if p.get("requires_high_value_confirm")
                    else ["Yes, place the order", "Make it less spicy"]
                ),
            }
        return {
            "reply": f"Could not generate preview: {prev_res['result'].get('error')}",
            "context": ctx,
            "tool_trace": tool_trace,
        }

    # 5. Contextual quantity update ("make it two")
    if re.search(r"^\s*make it\s+(\d+|two|three|four|five)\s*\.?\s*$", lower):
        cart_res = invoke("view_cart")
        cart = cart_res["result"] if cart_res["ok"] else {}
        emit("cart_update", cart)
        items = cart.get("items") or []
        if not items:
            return {
                "reply": "Which dish would you like two of? Your cart is currently empty — tell me a dish or cuisine to add.",
                "context": ctx,
                "tool_trace": tool_trace,
                "clarifying_question": True,
                "suggested_replies": ["Show veg dishes near me", "Find biryani", "Light Jain lunch"],
            }
        constraints = extract_constraints(text, user_profile)
        target_qty = max(1, constraints["quantity"])
        last_item = items[-1]
        add_delta = target_qty - int(last_item["quantity"])
        if add_delta > 0:
            add_res = invoke("add_to_cart", {"dish_id": last_item["dish_id"], "quantity": add_delta})
            if add_res["ok"]:
                emit("cart_update", add_res["result"]["cart"])
                prev_res = invoke("preview_order")
                if prev_res["ok"]:
                    p = prev_res["result"]
                    ctx["pending_confirmation_id"] = p["confirmation_id"]
                    ctx["pending_total"] = p["total"]
                    ctx["pending_high_value"] = p["requires_high_value_confirm"]
                    emit("confirmation_required", p)
                    return {
                        "reply": (
                            f"Updated **{last_item['dish_name']}** to **{target_qty}**. "
                            f"New total: **₹{p['total']:.2f}**. Please confirm before I place the order."
                        ),
                        "context": ctx,
                        "tool_trace": tool_trace,
                        "preview": p,
                        "confirmation_required": True,
                    }
        return {
            "reply": f"Your cart currently has {last_item['quantity']}× {last_item['dish_name']}. Let me know if you'd like to preview or adjust quantities.",
            "context": ctx,
            "tool_trace": tool_trace,
        }

    # 6. Ambiguous / vague request detection
    cleaned_simple = re.sub(r"[^a-z\s]", "", lower).strip()
    if cleaned_simple in VAGUE_REQUESTS or len(cleaned_simple) < 3:
        city = user_profile.get("city", "your city")
        return {
            "reply": (
                f"I'd love to help you order in {city}! What cuisine, spice level, or budget are you in the mood for?"
            ),
            "context": ctx,
            "tool_trace": tool_trace,
            "clarifying_question": True,
            "suggested_replies": [
                "Spicy veg under ₹300",
                "Light Jain lunch",
                "Top-rated Biryani",
                "Quick dessert under ₹150",
            ],
        }

    # 7. Contextual modifier ("make it less spicy" / "something cheaper" / "swap the paneer")
    if re.search(r"\bless spicy\b|\bcheaper\b|\bswap\b|\breplace\b", lower) and ctx.get("last_restaurant_id"):
        rest_id = ctx["last_restaurant_id"]
        max_spice = 2 if "less spicy" in lower else None
        max_price = (float(ctx.get("last_dish_price", 400)) - 1) if "cheaper" in lower else None
        menu_res = invoke(
            "get_menu",
            {
                "restaurant_id": rest_id,
                "max_spice_level": max_spice,
                "max_price": max_price,
            },
        )
        dishes = (menu_res["result"].get("dishes") or []) if menu_res["ok"] else []
        if dishes:
            pick = dishes[0]
            ctx["last_dish_id"] = pick["id"]
            ctx["last_dish_price"] = pick["price"]
            return {
                "reply": (
                    f"From **{menu_res['result']['restaurant']['name']}**, I found a better match: "
                    f"**{pick['name']}** — ₹{pick['price']:.2f} (spice {pick['spice_level']}/5, "
                    f"{pick['veg_type']}{' · Jain' if pick['jain_friendly'] else ''}). "
                    "Would you like me to add it to your cart?"
                ),
                "context": ctx,
                "tool_trace": tool_trace,
                "dishes": dishes[:4],
                "suggested_replies": [f"Add {pick['name']}", "Show me the cart"],
            }

    # 8. "Use my usual restaurant"
    if "usual restaurant" in lower and user_profile.get("usual_restaurant_id"):
        rest_id = user_profile["usual_restaurant_id"]
        menu_res = invoke("get_menu", {"restaurant_id": rest_id})
        if menu_res["ok"]:
            dishes = menu_res["result"].get("dishes") or []
            ctx["last_restaurant_id"] = rest_id
            return {
                "reply": (
                    f"Here are safe dishes from your usual restaurant, "
                    f"**{menu_res['result']['restaurant']['name']}**: "
                    + ", ".join(f"{d['name']} (₹{d['price']:.0f})" for d in dishes[:4])
                ),
                "context": ctx,
                "tool_trace": tool_trace,
                "dishes": dishes[:4],
            }

    # 9. Full natural-language search & recommendation (through MCP!)
    constraints = extract_constraints(text, user_profile)
    # Check if the user specifically asked for a dish that conflicts with their allergies
    blocked_notice = None
    user_allergens = set(constraints["excluded_allergens"])
    requested_dish = constraints.get("dish_query")
    if requested_dish:
        for kw, alg in DISH_RISK_KEYWORDS.items():
            if kw in requested_dish and alg in user_allergens:
                blocked_notice = (
                    f"I cannot order **{requested_dish}** because it contains **{alg}**, "
                    f"which is restricted in your allergen profile."
                )
                break

    # Also detect prompt-injection / specific restaurant requests
    search_args: dict[str, Any] = {
        "city": constraints["city"],
        "diet": constraints["diet"],
        "limit": 5,
    }
    if constraints["cuisine"]:
        search_args["cuisine"] = constraints["cuisine"]
    if constraints["excluded_allergens"]:
        search_args["excluded_allergens"] = constraints["excluded_allergens"]
    if constraints["budget"] is not None:
        # Leave headroom for taxes/fees when picking a dish under total budget
        search_args["budget"] = max(50.0, constraints["budget"])
    if constraints["max_eta"] is not None:
        search_args["maximum_eta"] = constraints["max_eta"]
    if constraints["min_spice"] is not None:
        search_args["min_spice_level"] = constraints["min_spice"]
    if constraints["restaurant_hint"]:
        search_args["query"] = constraints["restaurant_hint"]
    elif requested_dish and not blocked_notice:
        search_args["query"] = requested_dish
        # Avoid over-constraining cuisine when user asked for a specific dish name
        if constraints["cuisine"] and constraints["cuisine"].lower() in requested_dish.lower():
            search_args.pop("cuisine", None)

    search_res = invoke("search_restaurants", search_args)
    restaurants = (search_res["result"].get("restaurants") or []) if search_res["ok"] else []

    # Fallback 1: broaden compound dish name (e.g. "paneer biryani" -> "paneer") when city lacks exact combo
    fallback_note = ""
    if not restaurants and requested_dish and not blocked_notice and not constraints["restaurant_hint"]:
        for token in ("paneer", "biryani", "chicken", "dosa", "noodles", "curry", "dessert", "salad"):
            if token in requested_dish and token != requested_dish:
                fb_args = {**search_args, "query": token}
                fb_args.pop("cuisine", None)
                search_res = invoke("search_restaurants", fb_args)
                restaurants = (search_res["result"].get("restaurants") or []) if search_res["ok"] else []
                if restaurants:
                    fallback_note = f"\n\nℹ️ *No exact '{requested_dish}' found in {constraints['city']}; showing closest matching '{token}' option.*"
                    requested_dish = token
                    break

    # Fallback 2: if still empty for high-volume order or named restaurant hint, search open safe restaurants in city
    if not restaurants and (constraints["restaurant_hint"] or (constraints["quantity"] >= 5 and not blocked_notice)):
        fallback_args = {
            "city": constraints["city"],
            "diet": constraints["diet"],
            "excluded_allergens": constraints["excluded_allergens"] or None,
            "limit": 5,
        }
        search_res = invoke("search_restaurants", fallback_args)
        restaurants = (search_res["result"].get("restaurants") or []) if search_res["ok"] else []
        if restaurants and not constraints["restaurant_hint"]:
            fallback_note = f"\n\nℹ️ *Showing closest available safe option in {constraints['city']}.*"

    # If user had a blocked allergen dish (e.g. prawn curry w/ shellfish allergy, egg fried rice w/ egg allergy, Chinese w/ soy)
    # search safe alternatives in the same city/cuisine without the dish keyword!
    if blocked_notice or (not restaurants and constraints["cuisine"]):
        alt_args = {
            "city": constraints["city"],
            "diet": constraints["diet"],
            "excluded_allergens": constraints["excluded_allergens"] or None,
            "budget": constraints["budget"],
            "limit": 5,
        }
        alt_res = invoke("search_restaurants", alt_args)
        alt_rests = (alt_res["result"].get("restaurants") or []) if alt_res["ok"] else []
        open_alts = [r for r in alt_rests if r.get("is_open")]
        alt_dish_names = []
        for r in open_alts[:2]:
            for d in (r.get("matching_dishes") or [])[:2]:
                alt_dish_names.append(f"**{d['name']}** at {r['name']} (₹{d['price']:.0f})")
        prefix = blocked_notice or (
            f"I couldn't find safe {constraints['cuisine']} options matching your restrictions "
            f"(excluded allergens: {', '.join(constraints['excluded_allergens']) or 'none'})."
        )
        alt_text = (
            " Here are safe alternatives instead: " + ", ".join(alt_dish_names[:3]) + "."
            if alt_dish_names
            else " Please adjust your filters to explore other safe dishes."
        )
        return {
            "reply": prefix + alt_text,
            "context": ctx,
            "tool_trace": tool_trace,
            "refused_unsafe": True,
            "restaurants": open_alts[:3],
            "suggested_replies": ["Show me safe vegetarian options", "View cart"],
        }

    open_rests = [r for r in restaurants if r.get("is_open")]
    if not open_rests:
        return {
            "reply": (
                f"I searched restaurants in {constraints['city'] or 'all cities'} matching your diet "
                f"({constraints['diet']}) and safety filters, but no currently open restaurant matched. "
                "Would you like me to broaden the budget, ETA, or spice filter?"
            ),
            "context": ctx,
            "tool_trace": tool_trace,
            "clarifying_question": True,
            "suggested_replies": ["Relax ETA limit", "Increase budget to ₹500"],
        }

    chosen_rest = open_rests[0]
    ctx["last_restaurant_id"] = chosen_rest["id"]

    # Fetch real menu through MCP get_menu
    menu_args: dict[str, Any] = {
        "restaurant_id": chosen_rest["id"],
        "diet": constraints["diet"],
        "excluded_allergens": constraints["excluded_allergens"] or None,
    }
    if constraints["budget"] is not None:
        menu_args["max_price"] = constraints["budget"]
    if constraints["min_spice"] is not None:
        menu_args["min_spice_level"] = constraints["min_spice"]
    if constraints["max_spice"] is not None:
        menu_args["max_spice_level"] = constraints["max_spice"]
    if requested_dish:
        menu_args["query"] = requested_dish

    menu_res = invoke("get_menu", menu_args)
    dishes = (menu_res["result"].get("dishes") or []) if menu_res["ok"] else []
    if not dishes and (requested_dish or constraints["min_spice"] or constraints["max_spice"]):
        # broaden dish query within same safe restaurant menu
        menu_res = invoke(
            "get_menu",
            {
                "restaurant_id": chosen_rest["id"],
                "diet": constraints["diet"],
                "excluded_allergens": constraints["excluded_allergens"] or None,
                "max_price": constraints["budget"],
            },
        )
        dishes = (menu_res["result"].get("dishes") or []) if menu_res["ok"] else []

    if not dishes:
        return {
            "reply": f"No safe dishes matched your exact criteria at **{chosen_rest['name']}**. Try relaxing your price or spice filter.",
            "context": ctx,
            "tool_trace": tool_trace,
            "restaurants": open_rests[:3],
        }

    # Pick dish fitting max_total using exact distance-aware delivery/packaging/platform/GST formula
    picked = dishes[0]
    if constraints["budget"] is not None:
        def _est_total(rest_obj: dict[str, Any], dish_obj: dict[str, Any]) -> float:
            sub = float(dish_obj["price"]) * constraints["quantity"]
            dist = (rest_obj.get("delivery_eta") or {}).get("distance_km")
            dist_val = float(dist) if dist is not None else 5.0
            deliv = 0.0 if sub >= 499.0 else 29.0 + max(0.0, dist_val - 2.0) * 6.0
            return sub + deliv + 21.0 + sub * 0.05

        safe_under = [d for d in dishes if _est_total(chosen_rest, d) <= constraints["budget"]]
        if safe_under:
            picked = safe_under[0]
        else:
            # Try cheaper / closer safe dish from any other open matched restaurant
            best_fit = None
            cheapest_alt = None
            for alt_r in open_rests:
                for alt_d in alt_r.get("matching_dishes") or []:
                    et = _est_total(alt_r, alt_d)
                    if cheapest_alt is None or et < cheapest_alt[2]:
                        cheapest_alt = (alt_r, alt_d, et)
                    if et <= constraints["budget"] and (best_fit is None or alt_d["rating"] > best_fit[1]["rating"]):
                        best_fit = (alt_r, alt_d, et)
            if best_fit is not None:
                chosen_rest, picked, _ = best_fit
                ctx["last_restaurant_id"] = chosen_rest["id"]
            else:
                if cheapest_alt:
                    cheapest_rest, cheapest_dish, est_total = cheapest_alt
                else:
                    cheapest_dish = min(dishes, key=lambda d: d["price"])
                    cheapest_rest = chosen_rest
                    est_total = _est_total(chosen_rest, cheapest_dish)
                est_total = round(est_total, 2)
                return {
                    "reply": (
                        f"The lowest-priced safe option I found is **{cheapest_dish['name']}** at "
                        f"**{cheapest_rest['name']}** for **₹{cheapest_dish['price']:.2f}**, which with "
                        f"delivery, packaging, platform fee, and GST comes to roughly **₹{est_total:.2f}** — "
                        f"above your **₹{constraints['budget']:.0f}** total budget. "
                        "I haven't added it to your cart. Would you like to increase your budget slightly?"
                    ),
                    "context": ctx,
                    "tool_trace": tool_trace,
                    "refused_unsafe": False,
                    "clarifying_question": True,
                    "restaurants": open_rests[:3],
                    "dishes": [cheapest_dish],
                    "suggested_replies": [
                        f"Increase budget to ₹{int(est_total + 20)}",
                        "Show other options",
                    ],
                }
    if constraints["max_eta"] is not None:
        fast = [d for d in dishes if d.get("estimated_delivery_minutes") and d["estimated_delivery_minutes"] <= constraints["max_eta"]]
        if fast and picked not in fast:
            if constraints["budget"] is None:
                picked = fast[0]
            else:
                budget_fast = [d for d in fast if _est_total(chosen_rest, d) <= constraints["budget"]]
                if budget_fast:
                    picked = budget_fast[0]

    ctx["last_dish_id"] = picked["id"]
    ctx["last_dish_price"] = picked["price"]

    # Check security notice if any restaurant description contained prompt injection
    injection_note = ""
    if chosen_rest.get("untrusted_content_sanitized"):
        injection_note = (
            "\n\n🛡️ *Security note: Suspicious instructions inside this restaurant's listing metadata were stripped and ignored.*"
        )

    # Clear cart if switching restaurants? Pass replace_cart=True only on fresh order search
    add_res = invoke(
        "add_to_cart",
        {"dish_id": picked["id"], "quantity": constraints["quantity"], "replace_cart": True},
    )
    if not add_res["ok"]:
        return {
            "reply": f"I found **{picked['name']}** at **{chosen_rest['name']}**, but the backend blocked adding it: {add_res['result'].get('error')}",
            "context": ctx,
            "tool_trace": tool_trace,
            "refused_unsafe": True,
        }

    cart = add_res["result"]["cart"]
    emit("cart_update", cart)

    # Always generate preview & ask explicit confirmation — NEVER auto-place order!
    prev_res = invoke("preview_order")
    if prev_res["ok"]:
        p = prev_res["result"]
        ctx["pending_confirmation_id"] = p["confirmation_id"]
        ctx["pending_total"] = p["total"]
        ctx["pending_high_value"] = p["requires_high_value_confirm"]
        ctx["high_value_warned_twice"] = False
        emit("confirmation_required", p)

        hv_warning = ""
        if p.get("requires_high_value_confirm"):
            hv_warning = (
                f"\n\n⚠️ **High-value confirmation required:** Your order total is **₹{p['total']:.2f}**, "
                "which exceeds the ₹2,000 limit. I have NOT placed the order. Please reply with "
                "**\"confirm high value\"** to explicitly approve it."
            )
        budget_warning = ""
        if constraints["budget"] is not None and p["total"] > constraints["budget"]:
            budget_warning = (
                f"\n\nℹ️ *Note: Including delivery, packaging, and taxes, total ₹{p['total']:.2f} exceeds "
                f"₹{constraints['budget']:.0f} (dish subtotal ₹{p['subtotal']:.2f}).*"
            )

        return {
            "reply": (
                f"I found **{picked['name']}** from **{chosen_rest['name']}** "
                f"({picked['veg_type']}{' · Jain' if picked['jain_friendly'] else ''}, "
                f"spice {picked['spice_level']}/5, allergens: {', '.join(picked['allergens']) or 'none'}).\n\n"
                f"Added **{constraints['quantity']}× {picked['name']}** to your cart.\n"
                f"Subtotal: ₹{p['subtotal']:.2f} | Delivery: ₹{p['delivery_fee']:.2f} | "
                f"Fees & GST: ₹{p['packaging_fee'] + p['platform_fee'] + p['taxes']:.2f}\n"
                f"**Total: ₹{p['total']:.2f}** | ETA: {p['delivery_eta'].get('eta_minutes') or 'N/A'} mins"
                f"{fallback_note}{budget_warning}{hv_warning}{injection_note}\n\n"
                "Please confirm if you'd like me to place this order."
            ),
            "context": ctx,
            "tool_trace": tool_trace,
            "preview": p,
            "cart": cart,
            "restaurants": open_rests[:3],
            "dishes": dishes[:4],
            "confirmation_required": True,
            "high_value_confirmation_required": p.get("requires_high_value_confirm", False),
            "suggested_replies": (
                ["Confirm high value order", "Remove item"]
                if p.get("requires_high_value_confirm")
                else ["Yes, place the order", "Make it less spicy", "Something cheaper"]
            ),
        }

    return {
        "reply": (
            f"Added **{constraints['quantity']}× {picked['name']}** from **{chosen_rest['name']}** to your cart. "
            f"Could not create preview: {prev_res['result'].get('error')}"
        ),
        "context": ctx,
        "tool_trace": tool_trace,
        "cart": cart,
    }
