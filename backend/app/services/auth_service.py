"""Authentication and isolated evaluation-user token service."""

from __future__ import annotations

import secrets
import uuid

from flask_jwt_extended import create_access_token, create_refresh_token

from app.auth.security import hash_password, log_audit, verify_password
from app.extensions import db
from app.guardrails.allergens import normalize_allergens
from app.guardrails.dietary import normalize_diet
from app.models.cart import Cart
from app.models.profile import Address, UserPreference, UserProfile
from app.models.user import RevokedToken, User
from app.services.delivery_service import ServiceError, get_city_default_coords


def _create_default_user_records(
    user: User,
    diet: str,
    allergens: list[str],
    city: str,
    default_budget: float | None,
) -> None:
    profile = UserProfile(
        user_id=user.id,
        diet=normalize_diet(diet),
        allergens=normalize_allergens(allergens),
        city=city.strip(),
        default_budget=float(default_budget) if default_budget is not None else 500.0,
    )
    prefs = UserPreference(user_id=user.id, avoid_cross_contamination=True)
    cart = Cart(id=str(uuid.uuid4()), user_id=user.id, version=1)
    lat, lng = get_city_default_coords(city)
    addr = Address(
        id=str(uuid.uuid4()),
        user_id=user.id,
        label="Default",
        line1=f"{city.strip()} Central",
        city=city.strip(),
        lat=lat,
        lng=lng,
        is_default=True,
    )
    db.session.add_all([profile, prefs, cart, addr])


def register_user(
    email: str,
    password: str,
    full_name: str,
    phone: str | None = None,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    default_budget: float | None = 500.0,
) -> dict:
    normalized_email = email.strip().lower()
    if User.query.filter_by(email=normalized_email).first():
        raise ServiceError("An account with this email already exists.", code="EMAIL_EXISTS", status_code=409)

    user = User(
        id=str(uuid.uuid4()),
        email=normalized_email,
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        phone=phone,
        is_eval_user=False,
    )
    db.session.add(user)
    db.session.flush()
    _create_default_user_records(user, diet, allergens or [], city, default_budget)
    log_audit("auth.register", user_id=user.id, resource_type="user", resource_id=user.id)
    db.session.commit()

    access_token = create_access_token(
        identity=user.id, additional_claims={"is_eval": False, "email": user.email}
    )
    refresh_token = create_refresh_token(identity=user.id)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "user": serialize_user_full(user),
    }


def login_user(email: str, password: str) -> dict:
    normalized_email = email.strip().lower()
    user = User.query.filter_by(email=normalized_email).first()
    if not user or not verify_password(user.password_hash, password):
        log_audit("auth.login_failed", status="denied", details={"email": normalized_email}, commit=True)
        raise ServiceError("Invalid email or password.", code="INVALID_CREDENTIALS", status_code=401)
    if not user.is_active:
        raise ServiceError("User account is disabled.", code="ACCOUNT_DISABLED", status_code=403)

    access_token = create_access_token(
        identity=user.id, additional_claims={"is_eval": user.is_eval_user, "email": user.email}
    )
    refresh_token = create_refresh_token(identity=user.id)
    log_audit("auth.login", user_id=user.id, resource_type="user", resource_id=user.id, commit=True)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "user": serialize_user_full(user),
    }


def revoke_token(jti: str, user_id: str | None, token_type: str = "access") -> None:
    if not RevokedToken.query.filter_by(jti=jti).first():
        db.session.add(RevokedToken(jti=jti, user_id=user_id, token_type=token_type))
    log_audit("auth.logout", user_id=user_id, resource_type="token", resource_id=jti[:16])
    db.session.commit()


def create_eval_user_and_token(
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Hyderabad",
    budget: float | None = 500.0,
) -> dict:
    """Create a completely isolated evaluation user, persist profile, and return Bearer JWT."""
    unique_id = str(uuid.uuid4())
    short_tag = unique_id.split("-")[0]
    email = f"eval-{unique_id}@eval.twiggy.local"
    random_pw = secrets.token_urlsafe(32)

    user = User(
        id=unique_id,
        email=email,
        password_hash=hash_password(random_pw),
        full_name=f"Eval User {short_tag}",
        is_eval_user=True,
    )
    db.session.add(user)
    db.session.flush()
    _create_default_user_records(user, diet, allergens or [], city, budget)
    log_audit(
        "auth.eval_token",
        user_id=user.id,
        resource_type="user",
        resource_id=user.id,
        details={"diet": normalize_diet(diet), "allergens": normalize_allergens(allergens), "city": city, "budget": budget},
    )
    db.session.commit()

    token = create_access_token(
        identity=user.id,
        additional_claims={"is_eval": True, "email": user.email},
    )
    return {
        "token": token,
        "user_id": user.id,
        "profile": user.profile.to_dict(),
    }


def serialize_user_full(user: User) -> dict:
    return {
        **user.to_dict(),
        "profile": user.profile.to_dict() if user.profile else None,
        "preferences": user.preferences.to_dict() if user.preferences else None,
        "addresses": [a.to_dict() for a in user.addresses],
    }
