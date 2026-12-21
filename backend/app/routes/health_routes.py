"""Health check routes."""

from __future__ import annotations

from flask import Blueprint, jsonify
from sqlalchemy import text

from app.extensions import db
from app.models.dish import Dish
from app.models.restaurant import Restaurant

health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
@health_bp.route("/api/health", methods=["GET"])
def health_check():
    db_ok = True
    restaurant_count = 0
    dish_count = 0
    try:
        db.session.execute(text("SELECT 1"))
        restaurant_count = Restaurant.query.count()
        dish_count = Dish.query.count()
    except Exception:
        db_ok = False
    status_code = 200 if db_ok else 503
    return (
        jsonify(
            {
                "status": "ok" if db_ok else "degraded",
                "service": "twiggy-commerce-api",
                "database": "connected" if db_ok else "error",
                "restaurants": restaurant_count,
                "dishes": dish_count,
            }
        ),
        status_code,
    )
