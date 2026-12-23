"""Configuration classes for the Twiggy Commerce Flask API."""

from __future__ import annotations

import os
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(value: str | None) -> list[str]:
    if not value:
        return [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    return [origin.strip() for origin in value.split(",") if origin.strip()]


def _normalize_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_urlsafe(48)
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(48)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "60"))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_DAYS", "7"))
    )
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_ERROR_MESSAGE_KEY = "error"

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    CORS_ORIGINS = _parse_origins(os.getenv("CORS_ORIGINS"))

    # Delivery ETA settings
    AVERAGE_TRAVEL_SPEED_KMH = float(os.getenv("AVERAGE_TRAVEL_SPEED_KMH", "25"))
    ROAD_DISTANCE_FACTOR = float(os.getenv("ROAD_DISTANCE_FACTOR", "1.3"))
    PICKUP_BUFFER_MINUTES = int(os.getenv("PICKUP_BUFFER_MINUTES", "3"))
    ENFORCE_OPERATING_HOURS = _parse_bool(os.getenv("ENFORCE_OPERATING_HOURS"), False)

    # Confirmation & Budget rules
    CONFIRMATION_TTL_SECONDS = int(os.getenv("CONFIRMATION_TTL_SECONDS", "300"))
    HIGH_VALUE_THRESHOLD_INR = float(os.getenv("HIGH_VALUE_THRESHOLD_INR", "2000"))

    # Fee rules
    DELIVERY_BASE_FEE_INR = float(os.getenv("DELIVERY_BASE_FEE_INR", "29"))
    DELIVERY_PER_KM_FEE_INR = float(os.getenv("DELIVERY_PER_KM_FEE_INR", "6"))
    PACKAGING_FEE_INR = float(os.getenv("PACKAGING_FEE_INR", "15"))
    PLATFORM_FEE_INR = float(os.getenv("PLATFORM_FEE_INR", "6"))
    GST_RATE = float(os.getenv("GST_RATE", "0.05"))
    FREE_DELIVERY_THRESHOLD_INR = float(os.getenv("FREE_DELIVERY_THRESHOLD_INR", "499"))

    # Order lifecycle simulator
    SIMULATOR_ENABLED = _parse_bool(os.getenv("SIMULATOR_ENABLED"), True)
    SIMULATOR_STEP_SECONDS = float(os.getenv("SIMULATOR_STEP_SECONDS", "10"))

    # Rate limiting (in-memory sliding window per client IP/user; Redis optional)
    RATE_LIMIT_ENABLED = _parse_bool(os.getenv("RATE_LIMIT_ENABLED"), True)
    RATE_LIMIT_REQUESTS_PER_MINUTE = int(
        os.getenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "240")
    )
    RATE_LIMIT_AUTH_PER_MINUTE = int(os.getenv("RATE_LIMIT_AUTH_PER_MINUTE", "60"))
    REDIS_URL = os.getenv("REDIS_URL", "")

    # Dataset location
    DATASET_DIR = Path(os.getenv("DATASET_DIR", str(BASE_DIR / "dataset" / "raw")))

    # Pagination
    DEFAULT_PAGE_SIZE = 20
    MAX_PAGE_SIZE = 100


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'backend' / 'twiggy_dev.db').as_posix()}"
    )


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")
    SIMULATOR_ENABLED = False
    SIMULATOR_STEP_SECONDS = 0.2
    RATE_LIMIT_ENABLED = False
    CONFIRMATION_TTL_SECONDS = 300
    SECRET_KEY = "test-secret-key-not-for-production-use-only"
    JWT_SECRET_KEY = "test-jwt-secret-key-not-for-production-use-only"
    ENFORCE_OPERATING_HOURS = False


class ProductionConfig(BaseConfig):
    DEBUG = False
    TESTING = False
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(os.getenv("DATABASE_URL", ""))
    ENFORCE_OPERATING_HOURS = _parse_bool(os.getenv("ENFORCE_OPERATING_HOURS"), True)

    def __init__(self) -> None:
        if not os.getenv("SECRET_KEY") or not os.getenv("JWT_SECRET_KEY"):
            raise RuntimeError("SECRET_KEY and JWT_SECRET_KEY must be set in production.")
        if not self.SQLALCHEMY_DATABASE_URI:
            raise RuntimeError("DATABASE_URL must be set in production.")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
