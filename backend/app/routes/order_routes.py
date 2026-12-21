"""Order preview, placement, tracking (including SSE), and cancellation routes."""

from __future__ import annotations

import json
import time

from flask import Blueprint, Response, current_app, jsonify, request, stream_with_context
from pydantic import ValidationError

from app.auth.security import auth_required, get_current_user
from app.schemas.order_schema import CancelOrderSchema, PlaceOrderSchema, PreviewOrderSchema
from app.services.order_service import (
    cancel_order,
    list_user_orders,
    place_order,
    preview_order,
    track_order,
)

order_bp = Blueprint("orders", __name__, url_prefix="/api/orders")


@order_bp.route("/preview", methods=["POST"])
@auth_required
def preview_order_route():
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    try:
        data = PreviewOrderSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "Validation error", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400
    return jsonify(preview_order(user, address_id=data.address_id)), 200


@order_bp.route("", methods=["POST"])
@auth_required
def place_order_route():
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    try:
        data = PlaceOrderSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "A valid confirmation_id is required to place an order.", "code": "CONFIRMATION_REQUIRED", "details": exc.errors()}), 400
    return jsonify(place_order(user, data.confirmation_id, high_value_confirmed=data.high_value_confirmed)), 201


@order_bp.route("", methods=["GET"])
@auth_required
def list_orders_route():
    user = get_current_user()
    return jsonify({"orders": list_user_orders(user)}), 200


@order_bp.route("/<order_id>", methods=["GET"])
@auth_required
def track_order_route(order_id: str):
    user = get_current_user()
    return jsonify(track_order(user, order_id)), 200


@order_bp.route("/<order_id>/cancel", methods=["POST"])
@auth_required
def cancel_order_route(order_id: str):
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    try:
        data = CancelOrderSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "Validation error", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400
    return jsonify(cancel_order(user, order_id, reason=data.reason)), 200


@order_bp.route("/<order_id>/stream", methods=["GET"])
@auth_required
def stream_order_status(order_id: str):
    """SSE stream pushing real-time order status updates until terminal state."""
    user = get_current_user()
    user_id = user.id
    # Validate ownership immediately before opening stream
    initial = track_order(user, order_id)
    app = current_app._get_current_object()

    def event_stream():
        last_key = (initial["status"], len(initial["status_history"]))
        yield f"event: order_update\ndata: {json.dumps(initial)}\n\n"
        if initial["status"] in {"DELIVERED", "CANCELLED", "FAILED"}:
            return
        max_ticks = 60
        for _ in range(max_ticks):
            time.sleep(2.0)
            with app.app_context():
                from app.extensions import db
                from app.models.user import User as UserModel

                u = db.session.get(UserModel, user_id)
                if not u:
                    return
                db.session.expire_all()
                current = track_order(u, order_id)
                key = (current["status"], len(current["status_history"]))
                if key != last_key:
                    last_key = key
                    yield f"event: order_update\ndata: {json.dumps(current)}\n\n"
                else:
                    yield ": keepalive\n\n"
                if current["status"] in {"DELIVERED", "CANCELLED", "FAILED"}:
                    return

    return Response(
        stream_with_context(event_stream()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
