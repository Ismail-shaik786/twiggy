"""User profile, address, and preference service with strict ownership checks."""

from __future__ import annotations

import uuid

from app.auth.security import log_audit
from app.extensions import db
from app.guardrails.allergens import normalize_allergens
from app.guardrails.dietary import normalize_diet
from app.models.profile import Address, UserPreference, UserProfile
from app.models.restaurant import Restaurant
from app.models.user import User
from app.services.delivery_service import ServiceError, get_city_default_coords


def ensure_profile(user: User) -> UserProfile:
    if user.profile is None:
        user.profile = UserProfile(user_id=user.id, diet="veg", allergens=[], city="Bengaluru", default_budget=500.0)
        db.session.add(user.profile)
        db.session.flush()
    return user.profile


def ensure_preferences(user: User) -> UserPreference:
    if user.preferences is None:
        user.preferences = UserPreference(user_id=user.id, avoid_cross_contamination=True)
        db.session.add(user.preferences)
        db.session.flush()
    return user.preferences


def update_profile(user: User, data: dict) -> dict:
    profile = ensure_profile(user)
    if data.get("full_name") is not None:
        user.full_name = data["full_name"]
    if "phone" in data and data["phone"] is not None:
        user.phone = data["phone"]
    if data.get("diet") is not None:
        profile.diet = normalize_diet(data["diet"])
    if data.get("allergens") is not None:
        profile.allergens = normalize_allergens(data["allergens"])
    if data.get("city") is not None:
        profile.city = data["city"]
    if data.get("default_budget") is not None:
        profile.default_budget = float(data["default_budget"])
    if data.get("preferred_spice_level") is not None:
        profile.preferred_spice_level = int(data["preferred_spice_level"])
    if "usual_restaurant_id" in data and data["usual_restaurant_id"]:
        rest = db.session.get(Restaurant, data["usual_restaurant_id"])
        if not rest:
            raise ServiceError("Restaurant not found.", code="NOT_FOUND", status_code=404)
        profile.usual_restaurant_id = rest.id

    log_audit("profile.update", user_id=user.id, resource_type="profile", resource_id=user.id)
    db.session.commit()
    return {**user.to_dict(), "profile": profile.to_dict()}


def list_addresses(user: User) -> list[dict]:
    addrs = Address.query.filter_by(user_id=user.id).order_by(Address.is_default.desc(), Address.created_at.desc()).all()
    return [a.to_dict() for a in addrs]


def get_default_address(user: User) -> Address | None:
    addr = Address.query.filter_by(user_id=user.id, is_default=True).first()
    if addr:
        return addr
    return Address.query.filter_by(user_id=user.id).order_by(Address.created_at.asc()).first()


def create_address(user: User, data: dict) -> dict:
    city = data["city"]
    lat = data.get("lat")
    lng = data.get("lng")
    if lat is None or lng is None:
        dlat, dlng = get_city_default_coords(city)
        lat = lat if lat is not None else dlat
        lng = lng if lng is not None else dlng

    is_first = Address.query.filter_by(user_id=user.id).count() == 0
    make_default = bool(data.get("is_default")) or is_first
    if make_default:
        Address.query.filter_by(user_id=user.id, is_default=True).update({"is_default": False})

    addr = Address(
        id=str(uuid.uuid4()),
        user_id=user.id,
        label=data.get("label", "Home"),
        line1=data["line1"],
        line2=data.get("line2"),
        city=city,
        pincode=data.get("pincode"),
        lat=lat,
        lng=lng,
        is_default=make_default,
    )
    db.session.add(addr)
    log_audit("address.create", user_id=user.id, resource_type="address", resource_id=addr.id)
    db.session.commit()
    return addr.to_dict()


def update_address(user: User, address_id: str, data: dict) -> dict:
    addr = db.session.get(Address, address_id)
    if not addr:
        raise ServiceError("Address not found.", code="NOT_FOUND", status_code=404)
    if addr.user_id != user.id:
        raise ServiceError("Forbidden: cannot access another user's address.", code="FORBIDDEN", status_code=403)

    for field in ("label", "line1", "line2", "city", "pincode", "lat", "lng"):
        if field in data and data[field] is not None:
            setattr(addr, field, data[field])

    if data.get("is_default"):
        Address.query.filter(Address.user_id == user.id, Address.id != addr.id).update({"is_default": False})
        addr.is_default = True

    db.session.commit()
    return addr.to_dict()


def delete_address(user: User, address_id: str) -> None:
    addr = db.session.get(Address, address_id)
    if not addr:
        raise ServiceError("Address not found.", code="NOT_FOUND", status_code=404)
    if addr.user_id != user.id:
        raise ServiceError("Forbidden: cannot access another user's address.", code="FORBIDDEN", status_code=403)
    db.session.delete(addr)
    db.session.commit()


def update_preferences(user: User, data: dict) -> dict:
    prefs = ensure_preferences(user)
    if data.get("favorite_cuisines") is not None:
        prefs.favorite_cuisines = list(data["favorite_cuisines"])
    if "max_eta_minutes" in data:
        prefs.max_eta_minutes = data["max_eta_minutes"]
    if data.get("avoid_cross_contamination") is not None:
        prefs.avoid_cross_contamination = bool(data["avoid_cross_contamination"])
    if data.get("notify_order_updates") is not None:
        prefs.notify_order_updates = bool(data["notify_order_updates"])
    db.session.commit()
    return prefs.to_dict()
