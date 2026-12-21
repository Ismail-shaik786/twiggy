"""Cart REST API routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from app.auth.security import auth_required, get_current_user
from app.schemas.cart_schema import AddToCartSchema, UpdateCartItemSchema
from app.services.cart_service import (
    add_item_to_cart,
    clear_cart,
    get_or_create_cart,
    remove_cart_item,
    serialize_cart,
    update_cart_item,
)

cart_bp = Blueprint("cart", __name__, url_prefix="/api/cart")


@cart_bp.route("", methods=["GET"])
@auth_required
def view_cart_route():
    user = get_current_user()
    cart = get_or_create_cart(user)
    return jsonify(serialize_cart(cart, user)), 200


@cart_bp.route("/items", methods=["POST"])
@auth_required
def add_cart_item_route():
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    try:
        data = AddToCartSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "Validation error", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400
    return jsonify(add_item_to_cart(user, data.dish_id, data.quantity, data.replace_cart)), 201


@cart_bp.route("/items/<item_id>", methods=["PATCH", "PUT"])
@auth_required
def update_cart_item_route(item_id: str):
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    try:
        data = UpdateCartItemSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "Validation error", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400
    return jsonify(update_cart_item(user, item_id, data.quantity)), 200


@cart_bp.route("/items/<item_id>", methods=["DELETE"])
@auth_required
def remove_cart_item_route(item_id: str):
    user = get_current_user()
    return jsonify(remove_cart_item(user, item_id)), 200


@cart_bp.route("", methods=["DELETE"])
@auth_required
def clear_cart_route():
    user = get_current_user()
    return jsonify(clear_cart(user)), 200
