"""Cart management service with strict user isolation and guardrail enforcement."""

from __future__ import annotations

import uuid

from flask import current_app
from sqlalchemy.orm import joinedload

from app.auth.security import log_audit
from app.extensions import db
from app.guardrails.allergens import check_allergen_safety
from app.guardrails.budget import evaluate_budget
from app.guardrails.dietary import check_diet_compatibility
from app.models.cart import Cart, CartItem
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User
from app.services.delivery_service import (
    ServiceError,
    calculate_delivery_eta,
    check_restaurant_availability,
)
from app.services.restaurant_service import _resolve_user_location


def get_or_create_cart(user: User) -> Cart:
    cart = (
        Cart.query.options(
            joinedload(Cart.items).joinedload(CartItem.dish).joinedload(Dish.allergen_entries),
            joinedload(Cart.restaurant).joinedload(Restaurant.operating_hours),
        )
        .filter_by(user_id=user.id)
        .first()
    )
    if cart is None:
        cart = Cart(id=str(uuid.uuid4()), user_id=user.id, version=1)
        db.session.add(cart)
        db.session.commit()
    return cart


def validate_dish_for_user(dish: Dish, user: User) -> None:
    """Enforce diet, allergen, dish availability, and restaurant open status."""
    if not dish.is_available:
        raise ServiceError(
            f"Dish '{dish.name}' ({dish.id}) is currently unavailable.",
            code="DISH_UNAVAILABLE",
            status_code=409,
        )

    rest = dish.restaurant
    avail = check_restaurant_availability(rest)
    if not avail["is_open"]:
        raise ServiceError(
            avail["reason"] or f"Restaurant '{rest.name}' is closed and cannot accept orders.",
            code="RESTAURANT_CLOSED",
            status_code=409,
            details={"restaurant_id": rest.id, "open_hours": rest.open_hours_raw},
        )

    profile = user.profile
    prefs = user.preferences
    if profile:
        diet_result = check_diet_compatibility(
            profile.diet, dish.veg_type, dish.jain_friendly, dish.name
        )
        if not diet_result.allowed:
            log_audit(
                "guardrail.diet_blocked",
                user_id=user.id,
                resource_type="dish",
                resource_id=dish.id,
                status="blocked",
                details={"code": diet_result.code, "user_diet": profile.diet, "dish_veg_type": dish.veg_type},
                commit=True,
            )
            raise ServiceError(
                diet_result.reason or "Dish violates dietary preferences.",
                code=diet_result.code or "DIET_VIOLATION",
                status_code=400,
                details={"dish_id": dish.id, "user_diet": profile.diet, "veg_type": dish.veg_type, "jain_friendly": dish.jain_friendly},
            )

        allergen_result = check_allergen_safety(
            profile.allergens,
            dish.allergen_list,
            dish.allergens_verified,
            dish_name=dish.name,
            ingredients=dish.ingredients,
            cross_contamination_risks=dish.cross_contamination_risks,
            avoid_cross_contamination=(prefs.avoid_cross_contamination if prefs else True),
        )
        if not allergen_result.allowed:
            log_audit(
                "guardrail.allergen_blocked",
                user_id=user.id,
                resource_type="dish",
                resource_id=dish.id,
                status="blocked",
                details={"code": allergen_result.code, "restricted": profile.allergens, "dish_allergens": dish.allergen_list},
                commit=True,
            )
            raise ServiceError(
                allergen_result.reason or "Dish violates allergen restrictions.",
                code=allergen_result.code or "ALLERGEN_VIOLATION",
                status_code=400,
                details={
                    "dish_id": dish.id,
                    "restricted_allergens": list(profile.allergens or []),
                    "dish_allergens": dish.allergen_list,
                    "allergens_verified": dish.allergens_verified,
                },
            )


def compute_charges(subtotal: float, distance_km: float | None = None, item_count: int = 0) -> dict:
    if item_count == 0 or subtotal <= 0:
        return {
            "subtotal": 0.0,
            "delivery_fee": 0.0,
            "packaging_fee": 0.0,
            "platform_fee": 0.0,
            "taxes": 0.0,
            "total": 0.0,
        }

    base_delivery = float(current_app.config.get("DELIVERY_BASE_FEE_INR", 29.0))
    per_km = float(current_app.config.get("DELIVERY_PER_KM_FEE_INR", 6.0))
    free_threshold = float(current_app.config.get("FREE_DELIVERY_THRESHOLD_INR", 499.0))
    packaging = float(current_app.config.get("PACKAGING_FEE_INR", 15.0))
    platform = float(current_app.config.get("PLATFORM_FEE_INR", 6.0))
    gst_rate = float(current_app.config.get("GST_RATE", 0.05))

    if subtotal >= free_threshold:
        delivery_fee = 0.0
    else:
        dist = float(distance_km) if distance_km is not None else 2.5
        delivery_fee = round(base_delivery + max(0.0, dist - 2.0) * per_km, 2)

    taxes = round(subtotal * gst_rate, 2)
    total = round(subtotal + delivery_fee + packaging + platform + taxes, 2)
    return {
        "subtotal": round(subtotal, 2),
        "delivery_fee": delivery_fee,
        "packaging_fee": packaging,
        "platform_fee": platform,
        "taxes": taxes,
        "total": total,
    }


def serialize_cart(cart: Cart, user: User) -> dict:
    items_out: list[dict] = []
    validation_errors: list[dict] = []
    subtotal = 0.0
    max_prep = 0
    rest = cart.restaurant

    for item in cart.items:
        dish = item.dish
        if not dish:
            continue
        if rest is None:
            rest = dish.restaurant
        line_total = round(float(dish.price) * item.quantity, 2)
        subtotal += line_total
        max_prep = max(max_prep, dish.prep_minutes)

        # Re-check live validity
        item_valid = True
        item_error = None
        try:
            validate_dish_for_user(dish, user)
        except ServiceError as exc:
            item_valid = False
            item_error = {"code": exc.code, "message": exc.message}
            validation_errors.append({"dish_id": dish.id, "dish_name": dish.name, **item_error})

        if abs(float(dish.price) - float(item.unit_price_snapshot)) > 0.01:
            validation_errors.append(
                {
                    "dish_id": dish.id,
                    "dish_name": dish.name,
                    "code": "PRICE_CHANGED",
                    "message": f"Price changed from ₹{item.unit_price_snapshot:.2f} to ₹{dish.price:.2f}.",
                }
            )

        items_out.append(
            {
                "id": item.id,
                "dish_id": dish.id,
                "dish_name": dish.name,
                "restaurant_id": dish.restaurant_id,
                "restaurant_name": dish.restaurant.name if dish.restaurant else None,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergen_list,
                "quantity": item.quantity,
                "unit_price": round(float(dish.price), 2),
                "line_total": line_total,
                "prep_minutes": dish.prep_minutes,
                "is_available": dish.is_available,
                "is_valid": item_valid,
                "validation_error": item_error,
            }
        )

    eta_info = None
    distance_km = None
    rest_out = None
    if rest and items_out:
        user_lat, user_lng, is_city_default = _resolve_user_location(user, rest.city)
        eta_info = calculate_delivery_eta(
            max_prep, rest.lat, rest.lng, user_lat, user_lng, is_default_city_location=is_city_default
        )
        distance_km = eta_info.get("distance_km")
        avail = check_restaurant_availability(rest)
        rest_out = {
            "id": rest.id,
            "name": rest.name,
            "city": rest.city,
            "cuisine": rest.cuisine,
            "is_open": avail["is_open"],
            "open_hours": rest.open_hours_raw,
        }

    charges = compute_charges(subtotal, distance_km=distance_km, item_count=len(items_out))
    budget_check = evaluate_budget(
        charges["total"],
        user_default_budget=(user.profile.default_budget if user.profile else None),
        high_value_threshold=float(current_app.config.get("HIGH_VALUE_THRESHOLD_INR", 2000.0)),
    )

    return {
        "cart_id": cart.id,
        "version": cart.version,
        "restaurant": rest_out,
        "items": items_out,
        "item_count": sum(i["quantity"] for i in items_out),
        **charges,
        "delivery_eta": eta_info,
        "budget": budget_check,
        "validation_status": "valid" if not validation_errors else "invalid",
        "validation_errors": validation_errors,
        "updated_at": cart.updated_at.isoformat() if cart.updated_at else None,
    }


def add_item_to_cart(user: User, dish_id: str, quantity: int = 1, replace_cart: bool = False) -> dict:
    if quantity < 1 or quantity > 50:
        raise ServiceError("Quantity must be between 1 and 50.", code="INVALID_QUANTITY", status_code=400)

    dish = (
        Dish.query.options(
            joinedload(Dish.restaurant).joinedload(Restaurant.operating_hours),
            joinedload(Dish.allergen_entries),
        )
        .filter_by(id=dish_id)
        .first()
    )
    if not dish:
        raise ServiceError(f"Dish '{dish_id}' not found.", code="NOT_FOUND", status_code=404)

    # Backend guardrail enforcement BEFORE mutating cart
    validate_dish_for_user(dish, user)

    cart = get_or_create_cart(user)
    if cart.items and cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        if not replace_cart:
            current_rest = db.session.get(Restaurant, cart.restaurant_id)
            raise ServiceError(
                f"Your cart already contains items from {current_rest.name if current_rest else cart.restaurant_id}. "
                "Clear your cart or pass replace_cart=true to switch restaurants.",
                code="RESTAURANT_CONFLICT",
                status_code=409,
                details={
                    "current_restaurant_id": cart.restaurant_id,
                    "new_restaurant_id": dish.restaurant_id,
                },
            )
        CartItem.query.filter_by(cart_id=cart.id).delete()
        db.session.flush()

    cart.restaurant_id = dish.restaurant_id
    existing = CartItem.query.filter_by(cart_id=cart.id, dish_id=dish.id).first()
    if existing:
        existing.quantity += quantity
        existing.unit_price_snapshot = float(dish.price)
    else:
        existing = CartItem(
            id=str(uuid.uuid4()),
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=quantity,
            unit_price_snapshot=float(dish.price),
        )
        db.session.add(existing)

    cart.version += 1
    log_audit(
        "cart.add_item",
        user_id=user.id,
        resource_type="cart",
        resource_id=cart.id,
        details={"dish_id": dish.id, "quantity": quantity},
    )
    db.session.commit()
    db.session.expire_all()
    cart = get_or_create_cart(user)
    return serialize_cart(cart, user)


def update_cart_item(user: User, item_id: str, quantity: int) -> dict:
    cart = get_or_create_cart(user)
    item = db.session.get(CartItem, item_id)
    if not item:
        raise ServiceError("Cart item not found.", code="NOT_FOUND", status_code=404)
    if item.cart_id != cart.id:
        raise ServiceError("Forbidden: cannot modify another user's cart item.", code="FORBIDDEN", status_code=403)

    if quantity <= 0:
        db.session.delete(item)
    else:
        validate_dish_for_user(item.dish, user)
        item.quantity = quantity
        item.unit_price_snapshot = float(item.dish.price)

    cart.version += 1
    db.session.flush()
    remaining = CartItem.query.filter_by(cart_id=cart.id).count()
    if remaining == 0:
        cart.restaurant_id = None

    db.session.commit()
    db.session.expire_all()
    return serialize_cart(get_or_create_cart(user), user)


def remove_cart_item(user: User, item_id: str) -> dict:
    return update_cart_item(user, item_id, 0)


def clear_cart(user: User) -> dict:
    cart = get_or_create_cart(user)
    CartItem.query.filter_by(cart_id=cart.id).delete()
    cart.restaurant_id = None
    cart.version += 1
    log_audit("cart.clear", user_id=user.id, resource_type="cart", resource_id=cart.id)
    db.session.commit()
    db.session.expire_all()
    return serialize_cart(get_or_create_cart(user), user)
