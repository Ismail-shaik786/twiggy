"""User profile, delivery addresses, and preferences models."""

from __future__ import annotations

from app.extensions import db
from app.models.user import utcnow


class UserProfile(db.Model):
    __tablename__ = "user_profiles"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.String(36),
        db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    diet = db.Column(db.String(20), nullable=False, default="veg")
    allergens = db.Column(db.JSON, nullable=False, default=list)
    city = db.Column(db.String(80), nullable=False, default="Bengaluru")
    default_budget = db.Column(db.Float, nullable=True, default=500.0)
    preferred_spice_level = db.Column(db.Integer, nullable=True)
    usual_restaurant_id = db.Column(
        db.String(16), db.ForeignKey("restaurants.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user = db.relationship("User", back_populates="profile")

    def to_dict(self) -> dict:
        return {
            "diet": self.diet,
            "allergens": list(self.allergens or []),
            "city": self.city,
            "default_budget": self.default_budget,
            "preferred_spice_level": self.preferred_spice_level,
            "usual_restaurant_id": self.usual_restaurant_id,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Address(db.Model):
    __tablename__ = "addresses"

    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.String(36),
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    label = db.Column(db.String(64), nullable=False, default="Home")
    line1 = db.Column(db.String(255), nullable=False)
    line2 = db.Column(db.String(255), nullable=True)
    city = db.Column(db.String(80), nullable=False, index=True)
    pincode = db.Column(db.String(16), nullable=True)
    lat = db.Column(db.Float, nullable=True)
    lng = db.Column(db.Float, nullable=True)
    is_default = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user = db.relationship("User", back_populates="addresses")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "line1": self.line1,
            "line2": self.line2,
            "city": self.city,
            "pincode": self.pincode,
            "lat": self.lat,
            "lng": self.lng,
            "is_default": self.is_default,
            "formatted": ", ".join(p for p in [self.line1, self.line2, self.city, self.pincode] if p),
        }


class UserPreference(db.Model):
    __tablename__ = "user_preferences"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.String(36),
        db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    favorite_cuisines = db.Column(db.JSON, nullable=False, default=list)
    max_eta_minutes = db.Column(db.Integer, nullable=True)
    avoid_cross_contamination = db.Column(db.Boolean, nullable=False, default=True)
    notify_order_updates = db.Column(db.Boolean, nullable=False, default=True)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    user = db.relationship("User", back_populates="preferences")

    def to_dict(self) -> dict:
        return {
            "favorite_cuisines": list(self.favorite_cuisines or []),
            "max_eta_minutes": self.max_eta_minutes,
            "avoid_cross_contamination": self.avoid_cross_contamination,
            "notify_order_updates": self.notify_order_updates,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
