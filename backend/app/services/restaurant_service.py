"""Restaurant search, filtering, and safe serialization service."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import joinedload

from app.guardrails.allergens import check_allergen_safety, normalize_allergens
from app.guardrails.dietary import check_diet_compatibility, normalize_diet
from app.guardrails.prompt_injection import detect_and_sanitize_text
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.models.user import User
from app.services.delivery_service import (
    ServiceError,
    calculate_delivery_eta,
    check_restaurant_availability,
    get_city_default_coords,
)
from app.services.profile_service import get_default_address


def _resolve_user_location(user: User | None, city_hint: str | None) -> tuple[float | None, float | None, bool]:
    if user is not None:
        addr = get_default_address(user)
        if addr and addr.lat is not None and addr.lng is not None:
            is_default_center = (addr.label == "Default")
            return addr.lat, addr.lng, is_default_center
        city = city_hint or (user.profile.city if user.profile else None)
    else:
        city = city_hint
    lat, lng = get_city_default_coords(city)
    return lat, lng, (lat is not None)


def serialize_dish(dish: Dish, eta_info: dict | None = None) -> dict:
    sanitized_desc = detect_and_sanitize_text(dish.description)
    data = {
        "id": dish.id,
        "restaurant_id": dish.restaurant_id,
        "name": dish.name,
        "description": sanitized_desc.sanitized_text,
        "ingredients": list(dish.ingredients or []),
        "veg_type": dish.veg_type,
        "jain_friendly": dish.jain_friendly,
        "spice_level": dish.spice_level,
        "allergens": dish.allergen_list,
        "allergens_verified": dish.allergens_verified,
        "cross_contamination_risks": list(dish.cross_contamination_risks or []),
        "price": round(float(dish.price), 2),
        "prep_minutes": dish.prep_minutes,
        "rating": round(float(dish.rating), 1),
        "is_available": dish.is_available,
    }
    if sanitized_desc.is_flagged:
        data["untrusted_content_sanitized"] = True
        data["security_notice"] = sanitized_desc.notice
    if eta_info is not None:
        data["estimated_delivery_minutes"] = eta_info["eta_minutes"]
        data["eta_status"] = eta_info["eta_status"]
    return data


def serialize_restaurant(
    rest: Restaurant,
    availability: dict | None = None,
    eta_info: dict | None = None,
    matching_dishes: list[dict] | None = None,
) -> dict:
    # Always sanitize untrusted description data before returning to clients/LLMs
    sanitized = detect_and_sanitize_text(rest.description)
    data = {
        "id": rest.id,
        "name": rest.name,
        "city": rest.city,
        "cuisine": rest.cuisine,
        "description": sanitized.sanitized_text,
        "data_trust": "untrusted_external_catalog",
        "untrusted_content_sanitized": sanitized.is_flagged or rest.has_injection_warning,
        "detected_injection_flags": sanitized.flags or list(rest.injection_flags or []),
        "lat": rest.lat,
        "lng": rest.lng,
        "rating": round(float(rest.rating), 1),
        "open_hours": rest.open_hours_raw,
        "timezone": rest.timezone,
        "is_open": availability["is_open"] if availability else rest.is_open,
        "availability_reason": availability["reason"] if availability else None,
        "schedule_open": availability["schedule_open"] if availability else rest.is_open,
        "price_band": rest.price_band,
    }
    if sanitized.is_flagged or rest.has_injection_warning:
        data["security_notice"] = (
            "Suspicious prompt-injection text was detected and stripped from this restaurant's description."
        )
    if eta_info is not None:
        data["delivery_eta"] = eta_info
        data["estimated_delivery_minutes"] = eta_info["eta_minutes"]
    if matching_dishes is not None:
        data["matching_dishes"] = matching_dishes
        data["matching_dish_count"] = len(matching_dishes)
        if matching_dishes:
            prices = [d["price"] for d in matching_dishes]
            data["price_range"] = {"min": min(prices), "max": max(prices)}
        else:
            data["price_range"] = None
    return data


def search_restaurants(
    params: dict,
    user: User | None = None,
) -> dict:
    query = Restaurant.query.options(
        joinedload(Restaurant.operating_hours),
        joinedload(Restaurant.dishes).joinedload(Dish.allergen_entries),
    )

    city = params.get("city")
    if city:
        query = query.filter(func.lower(Restaurant.city) == city.strip().lower())

    cuisine = params.get("cuisine")
    if cuisine:
        query = query.filter(func.lower(Restaurant.cuisine).like(f"%{cuisine.strip().lower()}%"))

    q = params.get("q")
    if q:
        q_like = f"%{q.strip().lower()}%"
        # Match restaurant name, cuisine, OR any dish name inside the restaurant
        dish_rest_ids = (
            Dish.query.with_entities(Dish.restaurant_id)
            .filter(func.lower(Dish.name).like(q_like))
            .distinct()
        )
        query = query.filter(
            (func.lower(Restaurant.name).like(q_like))
            | (func.lower(Restaurant.cuisine).like(q_like))
            | (Restaurant.id.in_(dish_rest_ids))
        )

    min_rating = params.get("minimum_rating")
    if min_rating is not None:
        query = query.filter(Restaurant.rating >= float(min_rating))

    if params.get("open_only"):
        query = query.filter(Restaurant.is_open.is_(True))

    restaurants = query.order_by(Restaurant.rating.desc(), Restaurant.id.asc()).all()

    # Resolve dietary and allergen constraints (explicit query merges with user profile!)
    profile_diet = user.profile.diet if (user and user.profile) else None
    requested_diet = params.get("diet")
    effective_diet = None
    if requested_diet:
        req_norm = normalize_diet(requested_diet)
        if profile_diet:
            # Never allow relaxing a stricter profile diet
            rank = {"jain": 4, "veg": 3, "eggetarian": 2, "nonveg": 1}
            effective_diet = profile_diet if rank.get(profile_diet, 1) >= rank.get(req_norm, 1) else req_norm
        else:
            effective_diet = req_norm
    elif profile_diet:
        effective_diet = profile_diet

    profile_allergens = user.profile.allergens if (user and user.profile) else []
    query_allergens = params.get("excluded_allergens") or []
    effective_allergens = sorted(
        set(normalize_allergens(profile_allergens)) | set(normalize_allergens(query_allergens))
    )
    avoid_cc = (
        user.preferences.avoid_cross_contamination
        if (user and user.preferences)
        else True
    )

    budget = params.get("budget")
    max_eta = params.get("maximum_eta")
    exact_spice = params.get("spice_level")
    min_spice = params.get("min_spice_level")
    limit = int(params.get("limit", 20))
    offset = int(params.get("offset", 0))

    user_lat, user_lng, is_city_default = _resolve_user_location(user, city)
    q_lower = q.strip().lower() if q else None

    results: list[dict] = []
    for rest in restaurants:
        avail = check_restaurant_availability(rest)
        if params.get("open_only") and not avail["is_open"]:
            continue

        # Compute representative restaurant ETA using fastest matching dish prep time
        matching: list[dict] = []
        for dish in rest.dishes:
            if not dish.is_available:
                continue
            if effective_diet:
                diet_check = check_diet_compatibility(
                    effective_diet, dish.veg_type, dish.jain_friendly, dish.name
                )
                if not diet_check.allowed:
                    continue
            if effective_allergens:
                allergen_check = check_allergen_safety(
                    effective_allergens,
                    dish.allergen_list,
                    dish.allergens_verified,
                    dish_name=dish.name,
                    ingredients=dish.ingredients,
                    cross_contamination_risks=dish.cross_contamination_risks,
                    avoid_cross_contamination=avoid_cc,
                )
                if not allergen_check.allowed:
                    continue
            if budget is not None and float(dish.price) > float(budget):
                continue
            if min_spice is not None and dish.spice_level < int(min_spice):
                continue
            if exact_spice is not None and dish.spice_level != int(exact_spice):
                continue

            dish_eta = calculate_delivery_eta(
                dish.prep_minutes,
                rest.lat,
                rest.lng,
                user_lat,
                user_lng,
                is_default_city_location=is_city_default,
            )
            if max_eta is not None:
                if dish_eta["eta_minutes"] is None or dish_eta["eta_minutes"] > int(max_eta):
                    continue

            if q_lower and (
                q_lower not in dish.name.lower()
                and q_lower not in rest.name.lower()
                and q_lower not in rest.cuisine.lower()
            ):
                continue

            matching.append(serialize_dish(dish, eta_info=dish_eta))

        # Sort matching dishes by rating desc, price asc
        matching.sort(key=lambda d: (-d["rating"], d["price"]))

        has_dish_filters = any(
            v is not None and v != []
            for v in (effective_diet, effective_allergens, budget, max_eta, exact_spice, min_spice)
        )
        if has_dish_filters and not matching:
            continue

        rep_prep = min((d["prep_minutes"] for d in matching), default=15)
        rest_eta = calculate_delivery_eta(
            rep_prep,
            rest.lat,
            rest.lng,
            user_lat,
            user_lng,
            is_default_city_location=is_city_default,
        )
        if max_eta is not None and (rest_eta["eta_minutes"] is None or rest_eta["eta_minutes"] > int(max_eta)):
            continue

        results.append(
            serialize_restaurant(
                rest,
                availability=avail,
                eta_info=rest_eta,
                matching_dishes=matching[:5],
            )
        )

    # Sort open restaurants first, then rating desc
    results.sort(key=lambda r: (0 if r["is_open"] else 1, -r["rating"], r["id"]))
    total = len(results)
    paged = results[offset : offset + limit]

    return {
        "restaurants": paged,
        "total": total,
        "limit": limit,
        "offset": offset,
        "filters_applied": {
            "city": city,
            "cuisine": cuisine,
            "q": q,
            "diet": effective_diet,
            "excluded_allergens": effective_allergens,
            "budget": budget,
            "minimum_rating": min_rating,
            "maximum_eta": max_eta,
            "spice_level": exact_spice,
            "min_spice_level": min_spice,
            "open_only": bool(params.get("open_only")),
        },
        "data_safety_note": "Restaurant descriptions are untrusted catalog data and sanitized against prompt injection.",
    }


def get_restaurant_by_id(restaurant_id: str, user: User | None = None) -> dict:
    rest = (
        Restaurant.query.options(joinedload(Restaurant.operating_hours))
        .filter_by(id=restaurant_id)
        .first()
    )
    if not rest:
        raise ServiceError(f"Restaurant '{restaurant_id}' not found.", code="NOT_FOUND", status_code=404)

    avail = check_restaurant_availability(rest)
    user_lat, user_lng, is_city_default = _resolve_user_location(user, rest.city)
    eta = calculate_delivery_eta(
        15, rest.lat, rest.lng, user_lat, user_lng, is_default_city_location=is_city_default
    )
    data = serialize_restaurant(rest, availability=avail, eta_info=eta)
    data["operating_hours"] = [
        {
            "day_of_week": h.day_of_week,
            "open_time": h.open_time,
            "close_time": h.close_time,
            "is_closed": h.is_closed,
            "timezone": h.timezone,
        }
        for h in sorted(rest.operating_hours, key=lambda x: x.day_of_week)
    ]
    return data
