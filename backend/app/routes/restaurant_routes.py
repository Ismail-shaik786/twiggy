"""Restaurant search, detail, and menu routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import verify_jwt_in_request
from pydantic import ValidationError

from app.auth.security import get_current_user
from app.schemas.dish_schema import DishFilterParams
from app.schemas.restaurant_schema import RestaurantSearchParams
from app.services.menu_service import get_restaurant_menu
from app.services.restaurant_service import get_restaurant_by_id, search_restaurants

restaurant_bp = Blueprint("restaurants", __name__, url_prefix="/api/restaurants")


def _optional_user():
    try:
        verify_jwt_in_request(optional=True)
        return get_current_user()
    except Exception:
        return None


def _parse_list_arg(name: str) -> list[str]:
    values = request.args.getlist(name)
    out: list[str] = []
    for v in values:
        for part in v.split(","):
            if part.strip():
                out.append(part.strip())
    return out


@restaurant_bp.route("", methods=["GET"])
def list_restaurants_route():
    user = _optional_user()
    raw = {
        "q": request.args.get("q") or None,
        "city": request.args.get("city") or None,
        "cuisine": request.args.get("cuisine") or None,
        "diet": request.args.get("diet") or None,
        "budget": request.args.get("budget") or None,
        "minimum_rating": request.args.get("minimum_rating") or None,
        "maximum_eta": request.args.get("maximum_eta") or None,
        "spice_level": request.args.get("spice_level") or None,
        "min_spice_level": request.args.get("min_spice_level") or None,
        "excluded_allergens": _parse_list_arg("excluded_allergens"),
        "open_only": request.args.get("open_only", "false").lower() in {"1", "true", "yes"},
        "limit": request.args.get("limit", 20),
        "offset": request.args.get("offset", 0),
    }
    try:
        params = RestaurantSearchParams.model_validate(raw)
    except ValidationError as exc:
        return jsonify({"error": "Invalid query parameters", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400
    return jsonify(search_restaurants(params.model_dump(), user=user)), 200


@restaurant_bp.route("/<restaurant_id>", methods=["GET"])
def get_restaurant_route(restaurant_id: str):
    user = _optional_user()
    return jsonify(get_restaurant_by_id(restaurant_id, user=user)), 200


@restaurant_bp.route("/<restaurant_id>/menu", methods=["GET"])
def get_restaurant_menu_route(restaurant_id: str):
    user = _optional_user()
    # Allow UI browsing without profile filtering only if enforce_profile=false explicitly requested
    enforce_profile = request.args.get("enforce_profile", "true").lower() not in {"0", "false", "no"}
    raw = {
        "q": request.args.get("q") or None,
        "diet": request.args.get("diet") or None,
        "veg_only": request.args.get("veg_only") or None,
        "jain_only": request.args.get("jain_only") or None,
        "excluded_allergens": _parse_list_arg("excluded_allergens"),
        "min_price": request.args.get("min_price") or None,
        "max_price": request.args.get("max_price") or None,
        "spice_level": request.args.get("spice_level") or None,
        "min_spice_level": request.args.get("min_spice_level") or None,
        "max_spice_level": request.args.get("max_spice_level") or None,
        "max_prep_minutes": request.args.get("max_prep_minutes") or None,
        "available_only": request.args.get("available_only", "true").lower() not in {"0", "false", "no"},
    }
    try:
        params = DishFilterParams.model_validate(raw)
    except ValidationError as exc:
        return jsonify({"error": "Invalid menu filters", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400
    return (
        jsonify(
            get_restaurant_menu(
                restaurant_id,
                params.model_dump(),
                user=user,
                enforce_profile_safety=enforce_profile,
            )
        ),
        200,
    )
