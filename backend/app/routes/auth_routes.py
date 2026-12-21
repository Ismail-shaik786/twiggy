"""Authentication and evaluation token routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)
from pydantic import ValidationError

from app.auth.security import apply_rate_limit, auth_required, get_current_user
from app.extensions import db
from app.models.user import User
from app.schemas.auth_schema import EvalTokenSchema, LoginSchema, RegisterSchema
from app.services.auth_service import (
    create_eval_user_and_token,
    login_user,
    register_user,
    revoke_token,
    serialize_user_full,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api")


def _rate_guard():
    allowed, retry = apply_rate_limit(bucket="auth", limit_key="RATE_LIMIT_AUTH_PER_MINUTE")
    if not allowed:
        return jsonify({"error": "Too many authentication requests. Please try again later.", "code": "RATE_LIMITED"}), 429, {"Retry-After": str(retry)}
    return None


@auth_bp.route("/auth/register", methods=["POST"])
def register():
    limited = _rate_guard()
    if limited:
        return limited
    body = request.get_json(silent=True) or {}
    try:
        data = RegisterSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "Validation error", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400

    result = register_user(
        email=data.email,
        password=data.password,
        full_name=data.full_name,
        phone=data.phone,
        diet=data.diet,
        allergens=data.allergens,
        city=data.city,
        default_budget=data.default_budget,
    )
    return jsonify(result), 201


@auth_bp.route("/auth/login", methods=["POST"])
def login():
    limited = _rate_guard()
    if limited:
        return limited
    body = request.get_json(silent=True) or {}
    try:
        data = LoginSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "Validation error", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400

    result = login_user(email=data.email, password=data.password)
    return jsonify(result), 200


@auth_bp.route("/auth/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    user = db.session.get(User, str(user_id))
    if not user or not user.is_active:
        return jsonify({"error": "User not found or inactive.", "code": "UNAUTHORIZED"}), 401
    access_token = create_access_token(
        identity=user.id, additional_claims={"is_eval": user.is_eval_user, "email": user.email}
    )
    return jsonify({"access_token": access_token, "token_type": "Bearer"}), 200


@auth_bp.route("/auth/logout", methods=["POST"])
@auth_required
def logout():
    claims = get_jwt()
    user = get_current_user()
    revoke_token(claims["jti"], user.id if user else None, token_type=claims.get("type", "access"))
    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.route("/auth/me", methods=["GET"])
@auth_required
def me():
    user = get_current_user()
    return jsonify(serialize_user_full(user)), 200


@auth_bp.route("/eval/token", methods=["POST"])
def eval_token():
    """Mandatory evaluation endpoint: creates a fresh isolated user + profile + Bearer token."""
    body = request.get_json(silent=True) or {}
    try:
        data = EvalTokenSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "Invalid evaluation profile payload.", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400

    result = create_eval_user_and_token(
        diet=data.diet,
        allergens=data.allergens,
        city=data.city,
        budget=data.budget,
    )
    return jsonify(result), 201
