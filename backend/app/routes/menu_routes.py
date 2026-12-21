"""Cross-restaurant dish search and detail routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import verify_jwt_in_request
from pydantic import ValidationError

from app.auth.security import get_current_user
from app.schemas.dish_schema import DishFilterParams
from app.services.menu_service import get_dish_detail, search_dishes

menu_bp = Blueprint("menu", __name__, url_prefix="/api/dishes")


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


@menu_bp.route("", methods=["GET"])
def search_dishes_route():
    user = _optional_user()
    raw = {
        "q": request.args.get("q") or None,
        "city": request.args.get("city") or None,
        "restaurant_id": request.args.get("restaurant_id") or None,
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
        "limit": request.args.get("limit", 50),
        "offset": request.args.get("offset", 0),
    }
    try:
        params = DishFilterParams.model_validate(raw)
    except ValidationError as exc:
        return jsonify({"error": "Invalid dish filters", "code": "VALIDATION_ERROR", "details": exc.errors()}), 400
    return jsonify(search_dishes(params.model_dump(), user=user)), 200


@menu_bp.route("/<dish_id>", methods=["GET"])
def get_dish_detail_route(dish_id: str):
    user = _optional_user()
    return jsonify(get_dish_detail(dish_id, user=user)), 200
