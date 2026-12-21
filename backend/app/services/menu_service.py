"""Menu retrieval and dish search service with dietary & allergen filtering."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import joinedload

from app.guardrails.allergens import check_allergen_safety, normalize_allergens
from app.guardrails.dietary import check_diet_compatibility, normalize_diet
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User
from app.services.delivery_service import (
    ServiceError,
    calculate_delivery_eta,
    check_restaurant_availability,
)
from app.services.restaurant_service import (
    _resolve_user_location,
    serialize_dish,
    serialize_restaurant,
)


def _merge_diet(requested_diet: str | None, user: User | None, enforce_profile: bool) -> str | None:
    profile_diet = user.profile.diet if (enforce_profile and user and user.profile) else None
    if requested_diet:
        req = normalize_diet(requested_diet)
        if profile_diet:
            rank = {"jain": 4, "veg": 3, "eggetarian": 2, "nonveg": 1}
            return profile_diet if rank.get(profile_diet, 1) >= rank.get(req, 1) else req
        return req
    return profile_diet


def _merge_allergens(requested: list[str] | None, user: User | None, enforce_profile: bool) -> list[str]:
    prof = user.profile.allergens if (enforce_profile and user and user.profile) else []
    return sorted(set(normalize_allergens(prof)) | set(normalize_allergens(requested)))


def get_restaurant_menu(
    restaurant_id: str,
    filters: dict,
    user: User | None = None,
    enforce_profile_safety: bool = True,
) -> dict:
    rest = (
        Restaurant.query.options(joinedload(Restaurant.operating_hours))
        .filter_by(id=restaurant_id)
        .first()
    )
    if not rest:
        raise ServiceError(f"Restaurant '{restaurant_id}' not found.", code="NOT_FOUND", status_code=404)

    avail = check_restaurant_availability(rest)
    user_lat, user_lng, is_city_default = _resolve_user_location(user, rest.city)
    effective_diet = _merge_diet(filters.get("diet"), user, enforce_profile_safety)
    effective_allergens = _merge_allergens(
        filters.get("excluded_allergens"), user, enforce_profile_safety
    )
    avoid_cc = (
        user.preferences.avoid_cross_contamination if (user and user.preferences) else True
    )

    dishes = (
        Dish.query.options(joinedload(Dish.allergen_entries))
        .filter_by(restaurant_id=restaurant_id)
        .order_by(Dish.rating.desc(), Dish.price.asc())
        .all()
    )

    min_price = filters.get("min_price")
    max_price = filters.get("max_price")
    exact_spice = filters.get("spice_level")
    min_spice = filters.get("min_spice_level")
    max_spice = filters.get("max_spice_level")
    veg_only = filters.get("veg_only")
    jain_only = filters.get("jain_only")
    max_prep = filters.get("max_prep_minutes")
    q = (filters.get("q") or "").strip().lower()
    available_only = bool(filters.get("available_only", True))

    filtered: list[dict] = []
    for dish in dishes:
        if available_only and not dish.is_available:
            continue
        if q and q not in dish.name.lower():
            continue
        if veg_only and dish.veg_type != "veg":
            continue
        if jain_only and (dish.veg_type != "veg" or not dish.jain_friendly):
            continue
        if effective_diet:
            if not check_diet_compatibility(
                effective_diet, dish.veg_type, dish.jain_friendly, dish.name
            ).allowed:
                continue
        if effective_allergens:
            if not check_allergen_safety(
                effective_allergens,
                dish.allergen_list,
                dish.allergens_verified,
                dish_name=dish.name,
                ingredients=dish.ingredients,
                cross_contamination_risks=dish.cross_contamination_risks,
                avoid_cross_contamination=avoid_cc,
            ).allowed:
                continue
        if min_price is not None and float(dish.price) < float(min_price):
            continue
        if max_price is not None and float(dish.price) > float(max_price):
            continue
        if exact_spice is not None and dish.spice_level != int(exact_spice):
            continue
        if min_spice is not None and dish.spice_level < int(min_spice):
            continue
        if max_spice is not None and dish.spice_level > int(max_spice):
            continue
        if max_prep is not None and dish.prep_minutes > int(max_prep):
            continue

        eta_info = calculate_delivery_eta(
            dish.prep_minutes,
            rest.lat,
            rest.lng,
            user_lat,
            user_lng,
            is_default_city_location=is_city_default,
        )
        filtered.append(serialize_dish(dish, eta_info=eta_info))

    return {
        "restaurant": serialize_restaurant(rest, availability=avail),
        "dishes": filtered,
        "total": len(filtered),
        "filters_applied": {
            "diet": effective_diet,
            "excluded_allergens": effective_allergens,
            "min_price": min_price,
            "max_price": max_price,
            "spice_level": exact_spice,
            "min_spice_level": min_spice,
            "max_spice_level": max_spice,
            "veg_only": veg_only,
            "jain_only": jain_only,
            "max_prep_minutes": max_prep,
            "q": q or None,
        },
    }


def search_dishes(filters: dict, user: User | None = None) -> dict:
    query = Dish.query.join(Restaurant).options(
        joinedload(Dish.restaurant).joinedload(Restaurant.operating_hours),
        joinedload(Dish.allergen_entries),
    )

    if filters.get("restaurant_id"):
        query = query.filter(Dish.restaurant_id == filters["restaurant_id"])
    if filters.get("city"):
        query = query.filter(func.lower(Restaurant.city) == filters["city"].strip().lower())
    if filters.get("q"):
        q_like = f"%{filters['q'].strip().lower()}%"
        query = query.filter(
            func.lower(Dish.name).like(q_like) | func.lower(Restaurant.name).like(q_like)
        )
    if filters.get("available_only", True):
        query = query.filter(Dish.is_available.is_(True))
    if filters.get("min_price") is not None:
        query = query.filter(Dish.price >= float(filters["min_price"]))
    if filters.get("max_price") is not None:
        query = query.filter(Dish.price <= float(filters["max_price"]))
    if filters.get("spice_level") is not None:
        query = query.filter(Dish.spice_level == int(filters["spice_level"]))
    if filters.get("min_spice_level") is not None:
        query = query.filter(Dish.spice_level >= int(filters["min_spice_level"]))
    if filters.get("max_spice_level") is not None:
        query = query.filter(Dish.spice_level <= int(filters["max_spice_level"]))
    if filters.get("max_prep_minutes") is not None:
        query = query.filter(Dish.prep_minutes <= int(filters["max_prep_minutes"]))
    if filters.get("veg_only"):
        query = query.filter(Dish.veg_type == "veg")
    if filters.get("jain_only"):
        query = query.filter(Dish.veg_type == "veg", Dish.jain_friendly.is_(True))

    candidates = query.order_by(Dish.rating.desc(), Dish.price.asc()).all()
    effective_diet = _merge_diet(filters.get("diet"), user, enforce_profile=True)
    effective_allergens = _merge_allergens(
        filters.get("excluded_allergens"), user, enforce_profile=True
    )
    avoid_cc = (
        user.preferences.avoid_cross_contamination if (user and user.preferences) else True
    )
    user_lat, user_lng, is_city_default = _resolve_user_location(user, filters.get("city"))

    matched: list[dict] = []
    for dish in candidates:
        if effective_diet and not check_diet_compatibility(
            effective_diet, dish.veg_type, dish.jain_friendly, dish.name
        ).allowed:
            continue
        if effective_allergens and not check_allergen_safety(
            effective_allergens,
            dish.allergen_list,
            dish.allergens_verified,
            dish_name=dish.name,
            ingredients=dish.ingredients,
            cross_contamination_risks=dish.cross_contamination_risks,
            avoid_cross_contamination=avoid_cc,
        ).allowed:
            continue
        eta = calculate_delivery_eta(
            dish.prep_minutes,
            dish.restaurant.lat,
            dish.restaurant.lng,
            user_lat,
            user_lng,
            is_default_city_location=is_city_default,
        )
        d = serialize_dish(dish, eta_info=eta)
        d["restaurant_name"] = dish.restaurant.name
        d["restaurant_city"] = dish.restaurant.city
        d["restaurant_cuisine"] = dish.restaurant.cuisine
        d["restaurant_is_open"] = dish.restaurant.is_open
        matched.append(d)

    limit = int(filters.get("limit", 50))
    offset = int(filters.get("offset", 0))
    return {
        "dishes": matched[offset : offset + limit],
        "total": len(matched),
        "limit": limit,
        "offset": offset,
    }


def get_dish_detail(dish_id: str, user: User | None = None) -> dict:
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

    user_lat, user_lng, is_city_default = _resolve_user_location(user, dish.restaurant.city)
    eta = calculate_delivery_eta(
        dish.prep_minutes,
        dish.restaurant.lat,
        dish.restaurant.lng,
        user_lat,
        user_lng,
        is_default_city_location=is_city_default,
    )
    avail = check_restaurant_availability(dish.restaurant)
    data = serialize_dish(dish, eta_info=eta)
    data["restaurant"] = serialize_restaurant(dish.restaurant, availability=avail)
    return data
