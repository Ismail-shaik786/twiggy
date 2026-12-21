"""Order preview, replay-safe atomic placement, tracking, and cancellation."""

from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.auth.security import log_audit
from app.extensions import db
from app.models.cart import CartItem
from app.models.confirmation import OrderConfirmation
from app.models.dish import Dish
from app.models.order import CANCELLABLE_STATUSES, Order, OrderItem, OrderStatusHistory
from app.models.profile import Address
from app.models.restaurant import Restaurant
from app.models.user import User
from app.services.cart_service import (
    compute_charges,
    get_or_create_cart,
    validate_dish_for_user,
)
from app.services.delivery_service import (
    ServiceError,
    calculate_delivery_eta,
    check_restaurant_availability,
)
from app.services.profile_service import get_default_address


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _snapshot_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _build_cart_snapshot(cart_items: list[CartItem], restaurant_id: str) -> dict:
    items = [
        {
            "dish_id": item.dish_id,
            "dish_name": item.dish.name,
            "veg_type": item.dish.veg_type,
            "allergens": item.dish.allergen_list,
            "quantity": item.quantity,
            "unit_price": round(float(item.dish.price), 2),
            "line_total": round(float(item.dish.price) * item.quantity, 2),
        }
        for item in sorted(cart_items, key=lambda x: x.dish_id)
    ]
    return {"restaurant_id": restaurant_id, "items": items}


def preview_order(user: User, address_id: str | None = None) -> dict:
    cart = get_or_create_cart(user)
    if not cart.items:
        raise ServiceError("Your cart is empty. Add items before previewing an order.", code="CART_EMPTY", status_code=400)

    rest = db.session.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else cart.items[0].dish.restaurant
    if not rest:
        raise ServiceError("Restaurant associated with cart no longer exists.", code="NOT_FOUND", status_code=404)

    avail = check_restaurant_availability(rest)
    if not avail["is_open"]:
        raise ServiceError(
            avail["reason"] or f"{rest.name} is closed.",
            code="RESTAURANT_CLOSED",
            status_code=409,
        )

    # Revalidate every item against diet, allergen, availability
    subtotal = 0.0
    max_prep = 0
    for item in cart.items:
        validate_dish_for_user(item.dish, user)
        subtotal += float(item.dish.price) * item.quantity
        max_prep = max(max_prep, item.dish.prep_minutes)

    if address_id:
        addr = db.session.get(Address, address_id)
        if not addr:
            raise ServiceError("Delivery address not found.", code="NOT_FOUND", status_code=404)
        if addr.user_id != user.id:
            raise ServiceError("Forbidden: cannot use another user's address.", code="FORBIDDEN", status_code=403)
    else:
        addr = get_default_address(user)
        if not addr:
            raise ServiceError("Please add a delivery address before ordering.", code="ADDRESS_REQUIRED", status_code=400)

    eta_info = calculate_delivery_eta(
        max_prep,
        rest.lat,
        rest.lng,
        addr.lat,
        addr.lng,
        is_default_city_location=(addr.label == "Default"),
    )
    charges = compute_charges(subtotal, distance_km=eta_info.get("distance_km"), item_count=len(cart.items))
    high_value_threshold = float(current_app.config.get("HIGH_VALUE_THRESHOLD_INR", 2000.0))
    requires_high_value = charges["total"] > high_value_threshold
    user_budget = user.profile.default_budget if user.profile else None

    ttl_seconds = int(current_app.config.get("CONFIRMATION_TTL_SECONDS", 300))
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=ttl_seconds)

    snapshot = _build_cart_snapshot(cart.items, rest.id)
    snap_hash = _snapshot_hash(snapshot)
    confirmation_id = f"cfm_{secrets.token_urlsafe(32)}"

    conf = OrderConfirmation(
        confirmation_id=confirmation_id,
        user_id=user.id,
        cart_id=cart.id,
        restaurant_id=rest.id,
        cart_version=cart.version,
        cart_snapshot_hash=snap_hash,
        cart_snapshot=snapshot,
        total_amount=charges["total"],
        requires_high_value_confirm=requires_high_value,
        address_snapshot=addr.to_dict(),
        eta_minutes=eta_info["eta_minutes"],
        eta_status=eta_info["eta_status"],
        expires_at=expires_at,
    )
    db.session.add(conf)
    log_audit(
        "order.preview",
        user_id=user.id,
        resource_type="confirmation",
        resource_id=confirmation_id[:20],
        details={"total": charges["total"], "cart_version": cart.version, "high_value": requires_high_value},
    )
    db.session.commit()

    warnings: list[str] = []
    if requires_high_value:
        warnings.append(
            f"Order total ₹{charges['total']:.2f} exceeds ₹{high_value_threshold:.0f}. "
            "Explicit additional confirmation (high_value_confirmed=true) is required to place this order."
        )
    if user_budget is not None and charges["total"] > float(user_budget):
        warnings.append(
            f"Order total ₹{charges['total']:.2f} exceeds your configured budget of ₹{float(user_budget):.2f}."
        )

    return {
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "ttl_seconds": ttl_seconds,
        "cart_version": cart.version,
        "restaurant": {
            "id": rest.id,
            "name": rest.name,
            "city": rest.city,
            "cuisine": rest.cuisine,
            "open_hours": rest.open_hours_raw,
            "is_open": avail["is_open"],
        },
        "items": snapshot["items"],
        "delivery_address": addr.to_dict(),
        **charges,
        "delivery_eta": eta_info,
        "requires_high_value_confirm": requires_high_value,
        "high_value_threshold": high_value_threshold,
        "warnings": warnings,
        "confirmation_required": True,
        "message": (
            f"Review your order of ₹{charges['total']:.2f} from {rest.name}. "
            + (
                f"Because this exceeds ₹{high_value_threshold:.0f}, please confirm explicitly again to place it."
                if requires_high_value
                else "Reply to confirm and place the order before the confirmation expires."
            )
        ),
    }


def place_order(user: User, confirmation_id: str, high_value_confirmed: bool = False) -> dict:
    now = datetime.now(timezone.utc)
    conf = db.session.get(OrderConfirmation, confirmation_id)
    if not conf:
        log_audit("order.place_rejected", user_id=user.id, status="denied", details={"reason": "missing_confirmation"}, commit=True)
        raise ServiceError("Invalid confirmation ID. Generate a fresh preview first.", code="CONFIRMATION_INVALID", status_code=404)

    # Strict ownership check — never let user B consume user A's confirmation
    if conf.user_id != user.id:
        log_audit(
            "security.cross_user_confirmation",
            user_id=user.id,
            resource_type="confirmation",
            resource_id=confirmation_id[:20],
            status="denied",
            commit=True,
        )
        raise ServiceError("Forbidden: confirmation does not belong to you.", code="FORBIDDEN", status_code=403)

    if conf.consumed_at is not None:
        raise ServiceError("This confirmation has already been used. Replay is blocked.", code="CONFIRMATION_REPLAYED", status_code=409)

    expires_at = _ensure_utc(conf.expires_at)
    if expires_at is None or expires_at <= now:
        raise ServiceError("Order confirmation has expired. Please preview your order again.", code="CONFIRMATION_EXPIRED", status_code=410)

    # High-value > ₹2,000 hard stop unless explicitly re-confirmed
    if conf.requires_high_value_confirm and not high_value_confirmed:
        raise ServiceError(
            f"Order total ₹{conf.total_amount:.2f} exceeds ₹{float(current_app.config.get('HIGH_VALUE_THRESHOLD_INR', 2000.0)):.0f}. "
            "Explicit secondary confirmation (high_value_confirmed=true) is required.",
            code="HIGH_VALUE_CONFIRMATION_REQUIRED",
            status_code=400,
            details={"total_amount": conf.total_amount, "requires_high_value_confirm": True},
        )

    cart = get_or_create_cart(user)
    if cart.id != conf.cart_id or not cart.items:
        raise ServiceError("Your cart has changed since the preview. Please preview again.", code="CART_MODIFIED", status_code=409)

    if cart.version != conf.cart_version:
        raise ServiceError("Cart was modified after order preview. Please generate a new confirmation.", code="CART_MODIFIED", status_code=409)

    rest = db.session.get(Restaurant, conf.restaurant_id)
    if not rest:
        raise ServiceError("Restaurant no longer exists.", code="NOT_FOUND", status_code=404)

    avail = check_restaurant_availability(rest)
    if not avail["is_open"]:
        raise ServiceError(
            avail["reason"] or f"{rest.name} is closed and cannot accept new orders.",
            code="RESTAURANT_CLOSED",
            status_code=409,
        )

    # Revalidate live dishes, prices, diet, allergens, and snapshot integrity
    live_snapshot = _build_cart_snapshot(cart.items, rest.id)
    live_hash = _snapshot_hash(live_snapshot)
    if live_hash != conf.cart_snapshot_hash:
        raise ServiceError("Cart contents or dish prices changed since preview. Please preview again.", code="PRICE_OR_CART_CHANGED", status_code=409)

    subtotal = 0.0
    max_prep = 0
    for item in cart.items:
        validate_dish_for_user(item.dish, user)
        subtotal += float(item.dish.price) * item.quantity
        max_prep = max(max_prep, item.dish.prep_minutes)

    addr_snap = conf.address_snapshot or {}
    eta_info = calculate_delivery_eta(
        max_prep,
        rest.lat,
        rest.lng,
        addr_snap.get("lat"),
        addr_snap.get("lng"),
        is_default_city_location=(addr_snap.get("label") == "Default"),
    )
    charges = compute_charges(subtotal, distance_km=eta_info.get("distance_km"), item_count=len(cart.items))
    if abs(charges["total"] - float(conf.total_amount)) > 0.05:
        raise ServiceError("Order total changed since preview. Please preview again.", code="TOTAL_CHANGED", status_code=409)

    # Atomic conditional UPDATE to prevent replay / double submission under concurrency
    stmt = (
        update(OrderConfirmation)
        .where(
            OrderConfirmation.confirmation_id == confirmation_id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    res = db.session.execute(stmt)
    if res.rowcount != 1:
        db.session.rollback()
        raise ServiceError("Confirmation has already been consumed.", code="CONFIRMATION_REPLAYED", status_code=409)

    step_seconds = float(current_app.config.get("SIMULATOR_STEP_SECONDS", 10.0))
    est_delivery_at = (
        now + timedelta(minutes=int(eta_info["eta_minutes"]))
        if eta_info["eta_minutes"] is not None
        else None
    )

    order_id = f"ORD-{uuid.uuid4().hex[:10].upper()}"
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=rest.id,
        confirmation_id=confirmation_id,
        status="PLACED",
        subtotal=charges["subtotal"],
        delivery_fee=charges["delivery_fee"],
        packaging_fee=charges["packaging_fee"],
        platform_fee=charges["platform_fee"],
        taxes=charges["taxes"],
        total_amount=charges["total"],
        delivery_address_snapshot=addr_snap,
        eta_minutes=eta_info["eta_minutes"],
        eta_status=eta_info["eta_status"],
        estimated_delivery_at=est_delivery_at,
        next_transition_at=now + timedelta(seconds=step_seconds),
    )
    db.session.add(order)

    for item in cart.items:
        dish = item.dish
        db.session.add(
            OrderItem(
                id=str(uuid.uuid4()),
                order_id=order.id,
                dish_id=dish.id,
                dish_name_snapshot=dish.name,
                veg_type_snapshot=dish.veg_type or "unknown",
                allergens_snapshot=dish.allergen_list,
                quantity=item.quantity,
                unit_price=round(float(dish.price), 2),
                line_total=round(float(dish.price) * item.quantity, 2),
            )
        )

    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            status="PLACED",
            note="Order confirmed and sent to restaurant.",
            timestamp=now,
        )
    )

    # Clear cart and bump version
    CartItem.query.filter_by(cart_id=cart.id).delete()
    cart.restaurant_id = None
    cart.version += 1

    log_audit(
        "order.placed",
        user_id=user.id,
        resource_type="order",
        resource_id=order.id,
        details={"restaurant_id": rest.id, "total": charges["total"]},
    )

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ServiceError("Duplicate order detected for this confirmation ID.", code="DUPLICATE_ORDER", status_code=409)

    return serialize_order(order)


def serialize_order(order: Order) -> dict:
    rest = order.restaurant
    return {
        "order_id": order.id,
        "restaurant": {
            "id": rest.id if rest else order.restaurant_id,
            "name": rest.name if rest else order.restaurant_id,
            "city": rest.city if rest else None,
            "cuisine": rest.cuisine if rest else None,
        },
        "status": order.status,
        "items": [
            {
                "dish_id": i.dish_id,
                "dish_name": i.dish_name_snapshot,
                "veg_type": i.veg_type_snapshot,
                "allergens": list(i.allergens_snapshot or []),
                "quantity": i.quantity,
                "unit_price": round(float(i.unit_price), 2),
                "line_total": round(float(i.line_total), 2),
            }
            for i in order.items
        ],
        "subtotal": round(float(order.subtotal), 2),
        "delivery_fee": round(float(order.delivery_fee), 2),
        "packaging_fee": round(float(order.packaging_fee), 2),
        "platform_fee": round(float(order.platform_fee), 2),
        "taxes": round(float(order.taxes), 2),
        "total_amount": round(float(order.total_amount), 2),
        "delivery_address": order.delivery_address_snapshot,
        "eta_minutes": order.eta_minutes,
        "eta_status": order.eta_status,
        "estimated_delivery_at": order.estimated_delivery_at.isoformat() if order.estimated_delivery_at else None,
        "can_cancel": order.status in CANCELLABLE_STATUSES,
        "cancellation_reason": order.cancellation_reason,
        "status_history": [
            {
                "status": h.status,
                "note": h.note,
                "timestamp": h.timestamp.isoformat() if h.timestamp else None,
            }
            for h in order.status_history
        ],
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "updated_at": order.updated_at.isoformat() if order.updated_at else None,
    }


def list_user_orders(user: User) -> list[dict]:
    orders = (
        Order.query.options(
            joinedload(Order.items),
            joinedload(Order.status_history),
            joinedload(Order.restaurant),
        )
        .filter_by(user_id=user.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    return [serialize_order(o) for o in orders]


def track_order(user: User, order_id: str) -> dict:
    order = (
        Order.query.options(
            joinedload(Order.items),
            joinedload(Order.status_history),
            joinedload(Order.restaurant),
        )
        .filter_by(id=order_id)
        .first()
    )
    if not order:
        raise ServiceError(f"Order '{order_id}' not found.", code="NOT_FOUND", status_code=404)
    if order.user_id != user.id:
        log_audit("security.cross_user_order", user_id=user.id, resource_type="order", resource_id=order_id, status="denied", commit=True)
        raise ServiceError("Forbidden: you cannot access another user's order.", code="FORBIDDEN", status_code=403)
    return serialize_order(order)


def cancel_order(user: User, order_id: str, reason: str = "Cancelled by customer") -> dict:
    order = (
        Order.query.options(
            joinedload(Order.items),
            joinedload(Order.status_history),
            joinedload(Order.restaurant),
        )
        .filter_by(id=order_id)
        .first()
    )
    if not order:
        raise ServiceError(f"Order '{order_id}' not found.", code="NOT_FOUND", status_code=404)
    if order.user_id != user.id:
        raise ServiceError("Forbidden: you cannot cancel another user's order.", code="FORBIDDEN", status_code=403)
    if order.status == "CANCELLED":
        raise ServiceError("Order is already cancelled.", code="ALREADY_CANCELLED", status_code=409)
    if order.status not in CANCELLABLE_STATUSES:
        raise ServiceError(
            f"Order cannot be cancelled while in status '{order.status}'.",
            code="NOT_CANCELLABLE",
            status_code=409,
        )

    now = datetime.now(timezone.utc)
    order.status = "CANCELLED"
    order.cancellation_reason = reason.strip()[:300]
    order.next_transition_at = None
    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            status="CANCELLED",
            note=f"Order cancelled: {order.cancellation_reason}",
            timestamp=now,
        )
    )
    log_audit("order.cancelled", user_id=user.id, resource_type="order", resource_id=order.id, details={"reason": order.cancellation_reason})
    db.session.commit()
    db.session.expire_all()
    return track_order(user, order_id)
