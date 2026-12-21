"""Delivery ETA calculation and restaurant operating-hours validation."""

from __future__ import annotations

import math
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from flask import current_app

from app.models.restaurant import Restaurant

CITY_DEFAULT_COORDS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "bangalore": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "new delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}


class ServiceError(Exception):
    """Structured error raised by services and formatted consistently by Flask."""

    def __init__(self, message: str, code: str = "BAD_REQUEST", status_code: int = 400, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


def get_city_default_coords(city: str | None) -> tuple[float, float] | tuple[None, None]:
    if not city:
        return (None, None)
    return CITY_DEFAULT_COORDS.get(city.strip().lower(), (None, None))


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in kilometers between two WGS84 points."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return r * c


def calculate_delivery_eta(
    prep_minutes: int | None,
    rest_lat: float | None,
    rest_lng: float | None,
    user_lat: float | None,
    user_lng: float | None,
    speed_kmh: float | None = None,
    road_factor: float | None = None,
    pickup_buffer: int | None = None,
    is_default_city_location: bool = False,
) -> dict:
    """Calculate delivery ETA = prep_minutes + distance-based travel time + pickup buffer.

    Formula:
      straight_km = haversine(restaurant, destination)
      road_km     = straight_km * ROAD_DISTANCE_FACTOR (default 1.3)
      travel_min  = ceil((road_km / AVERAGE_TRAVEL_SPEED_KMH) * 60) + PICKUP_BUFFER_MINUTES
      eta_minutes = prep_minutes + travel_min
    """
    if speed_kmh is None:
        speed_kmh = float(current_app.config.get("AVERAGE_TRAVEL_SPEED_KMH", 25.0))
    if road_factor is None:
        road_factor = float(current_app.config.get("ROAD_DISTANCE_FACTOR", 1.3))
    if pickup_buffer is None:
        pickup_buffer = int(current_app.config.get("PICKUP_BUFFER_MINUTES", 3))

    prep = int(prep_minutes) if prep_minutes is not None else 15

    if None in (rest_lat, rest_lng, user_lat, user_lng) or speed_kmh <= 0:
        return {
            "eta_minutes": None,
            "prep_minutes": prep,
            "travel_minutes": None,
            "distance_km": None,
            "eta_status": "unavailable",
            "note": "Exact coordinates unavailable; delivery ETA cannot be computed reliably.",
            "is_guaranteed": False,
        }

    straight_km = haversine_km(float(rest_lat), float(rest_lng), float(user_lat), float(user_lng))
    road_km = round(straight_km * road_factor, 2)
    # Guard against > 100 km cross-city calculations when user profile city != restaurant city
    if road_km > 100:
        return {
            "eta_minutes": None,
            "prep_minutes": prep,
            "travel_minutes": None,
            "distance_km": road_km,
            "eta_status": "out_of_range",
            "note": "Restaurant appears outside delivery range of the selected address.",
            "is_guaranteed": False,
        }

    travel_minutes = int(math.ceil((road_km / speed_kmh) * 60.0)) + pickup_buffer
    total_eta = prep + travel_minutes
    status = "estimated_city_center" if is_default_city_location else "estimated"
    return {
        "eta_minutes": total_eta,
        "prep_minutes": prep,
        "travel_minutes": travel_minutes,
        "distance_km": road_km,
        "eta_status": status,
        "note": (
            "Estimated using city-center default coordinates (not guaranteed)."
            if is_default_city_location
            else "Estimated using restaurant prep time + road-adjusted distance travel time (not guaranteed)."
        ),
        "is_guaranteed": False,
    }


def _parse_hhmm(value: str) -> time:
    parts = value.strip().split(":")
    return time(hour=int(parts[0]) % 24, minute=int(parts[1]) % 60)


def is_within_hours(current_time: time, open_time: time, close_time: time) -> bool:
    """Return True if current_time falls inside [open_time, close_time), supporting overnight windows."""
    if open_time == close_time:
        return True  # 24h open
    if open_time < close_time:
        return open_time <= current_time < close_time
    # Overnight wrap-around, e.g. 18:00-02:00
    return current_time >= open_time or current_time < close_time


def check_restaurant_availability(
    restaurant: Restaurant,
    as_of: datetime | None = None,
    enforce_clock_hours: bool | None = None,
) -> dict:
    """Validate both explicit restaurant is_open flag and schedule operating hours."""
    if enforce_clock_hours is None:
        enforce_clock_hours = bool(current_app.config.get("ENFORCE_OPERATING_HOURS", False))

    tz_name = restaurant.timezone or "Asia/Kolkata"
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = timezone.utc

    now_local = (as_of or datetime.now(timezone.utc)).astimezone(tz)
    weekday = now_local.weekday()  # 0=Mon .. 6=Sun

    schedule_open = True
    schedule_reason = None
    day_entry = next(
        (h for h in restaurant.operating_hours if h.day_of_week == weekday),
        None,
    )
    if day_entry is not None:
        if day_entry.is_closed:
            schedule_open = False
            schedule_reason = f"{restaurant.name} is closed on {now_local.strftime('%A')}s."
        else:
            open_t = _parse_hhmm(day_entry.open_time)
            close_t = _parse_hhmm(day_entry.close_time)
            if not is_within_hours(now_local.time(), open_t, close_t):
                schedule_open = False
                schedule_reason = (
                    f"{restaurant.name} operates {day_entry.open_time}-{day_entry.close_time} "
                    f"({tz_name}); currently {now_local.strftime('%H:%M')}."
                )
    elif restaurant.open_hours_raw and "-" in restaurant.open_hours_raw:
        open_s, close_s = restaurant.open_hours_raw.split("-", 1)
        open_t = _parse_hhmm(open_s)
        close_t = _parse_hhmm(close_s)
        if not is_within_hours(now_local.time(), open_t, close_t):
            schedule_open = False
            schedule_reason = (
                f"{restaurant.name} operates {restaurant.open_hours_raw} ({tz_name}); "
                f"currently {now_local.strftime('%H:%M')}."
            )

    if not restaurant.is_open:
        return {
            "is_open": False,
            "schedule_open": schedule_open,
            "open_hours": restaurant.open_hours_raw,
            "timezone": tz_name,
            "reason": f"{restaurant.name} is currently closed and not accepting orders.",
        }

    if enforce_clock_hours and not schedule_open:
        return {
            "is_open": False,
            "schedule_open": False,
            "open_hours": restaurant.open_hours_raw,
            "timezone": tz_name,
            "reason": schedule_reason or f"{restaurant.name} is outside operating hours.",
        }

    return {
        "is_open": True,
        "schedule_open": schedule_open,
        "open_hours": restaurant.open_hours_raw,
        "timezone": tz_name,
        "reason": None,
    }
