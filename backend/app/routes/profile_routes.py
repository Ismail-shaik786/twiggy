"""User profile, address, and preference routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from app.auth.security import auth_required, get_current_user
from app.schemas.profile_schema import (
    AddressCreateSchema,
    AddressUpdateSchema,
    PreferenceUpdateSchema,
    ProfileUpdateSchema,
)
from app.services.profile_service import (
    create_address,
    delete_address,
    ensure_preferences,
    ensure_profile,
    list_addresses,
    update_address,
    update_preferences,
    update_profile,
)

profile_bp = Blueprint("profile", __name__, url_prefix="/api/profile")


@profile_bp.route("", methods=["GET"])
@auth_required
def get_profile_route():
    user = get_current_user()
    profile = ensure_profile(user)
    return jsonify({**user.to_dict(), "profile": profile.to_dict()}), 200


@profile_bp.route("", methods=["PUT", "PATCH"])
@auth_required
def update_profile_route():
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    try:
        data = ProfileUpdateSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "Validation error", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400
    return jsonify(update_profile(user, data.model_dump(exclude_unset=True))), 200


@profile_bp.route("/addresses", methods=["GET"])
@auth_required
def list_addresses_route():
    user = get_current_user()
    return jsonify({"addresses": list_addresses(user)}), 200


@profile_bp.route("/addresses", methods=["POST"])
@auth_required
def create_address_route():
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    try:
        data = AddressCreateSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "Validation error", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400
    return jsonify(create_address(user, data.model_dump())), 201


@profile_bp.route("/addresses/<address_id>", methods=["PUT", "PATCH"])
@auth_required
def update_address_route(address_id: str):
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    try:
        data = AddressUpdateSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "Validation error", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400
    return jsonify(update_address(user, address_id, data.model_dump(exclude_unset=True))), 200


@profile_bp.route("/addresses/<address_id>", methods=["DELETE"])
@auth_required
def delete_address_route(address_id: str):
    user = get_current_user()
    delete_address(user, address_id)
    return jsonify({"message": "Address deleted."}), 200


@profile_bp.route("/preferences", methods=["GET"])
@auth_required
def get_preferences_route():
    user = get_current_user()
    return jsonify(ensure_preferences(user).to_dict()), 200


@profile_bp.route("/preferences", methods=["PUT", "PATCH"])
@auth_required
def update_preferences_route():
    user = get_current_user()
    body = request.get_json(silent=True) or {}
    try:
        data = PreferenceUpdateSchema.model_validate(body)
    except ValidationError as exc:
        return jsonify({"error": "Validation error", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400
    return jsonify(update_preferences(user, data.model_dump(exclude_unset=True))), 200
