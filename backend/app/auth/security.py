"""Security utilities: password hashing, user resolution, rate limiting, audit logs."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from functools import wraps
from typing import Any, Callable

from flask import current_app, g, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.user import AuditLog, User


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="pbkdf2:sha256:260000")


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def get_current_user() -> User | None:
    identity = get_jwt_identity()
    if not identity:
        return None
    cached = getattr(g, "current_user", None)
    if cached is not None and str(cached.id) == str(identity) and cached.is_active:
        return cached
    user = db.session.get(User, str(identity))
    if not user or not user.is_active:
        return None
    g.current_user = user
    return user


def auth_required(fn: Callable) -> Callable:
    """Require a valid, non-revoked JWT and resolve the active User onto flask.g."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        user = get_current_user()
        if user is None:
            return jsonify({"error": "Authentication required or user inactive.", "code": "UNAUTHORIZED"}), 401
        return fn(*args, **kwargs)

    return wrapper


def log_audit(
    action: str,
    user_id: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    status: str = "ok",
    details: dict[str, Any] | None = None,
    commit: bool = False,
) -> None:
    """Write a structured audit log entry (never store secrets or raw tokens)."""
    try:
        ip_addr = request.headers.get("X-Forwarded-For", request.remote_addr or "")
        ip_addr = ip_addr.split(",")[0].strip()[:64] if ip_addr else None
    except RuntimeError:
        ip_addr = None

    entry = AuditLog(
        user_id=user_id,
        action=action[:100],
        resource_type=resource_type[:64] if resource_type else None,
        resource_id=str(resource_id)[:64] if resource_id else None,
        status=status[:32],
        details=details or {},
        ip_address=ip_addr,
    )
    db.session.add(entry)
    if commit:
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            dq = self._buckets[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(window_seconds - (now - dq[0])))
                return False, retry_after
            dq.append(now)
            return True, 0


rate_limiter = SlidingWindowRateLimiter()


def apply_rate_limit(bucket: str = "api", limit_key: str = "RATE_LIMIT_REQUESTS_PER_MINUTE") -> tuple[bool, int]:
    if not current_app.config.get("RATE_LIMIT_ENABLED", True):
        return True, 0
    limit = int(current_app.config.get(limit_key, 240))
    ip_addr = (request.headers.get("X-Forwarded-For", request.remote_addr or "unknown")).split(",")[0].strip()
    key = f"{bucket}:{ip_addr}"
    return rate_limiter.check(key, limit=limit, window_seconds=60)
