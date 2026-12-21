"""Restaurant and operating hours models."""

from __future__ import annotations

from app.extensions import db
from app.models.user import utcnow


class Restaurant(db.Model):
    __tablename__ = "restaurants"

    id = db.Column(db.String(16), primary_key=True)  # R001..R120 preserved verbatim
    name = db.Column(db.String(160), nullable=False, index=True)
    city = db.Column(db.String(80), nullable=False, index=True)
    cuisine = db.Column(db.String(80), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    has_injection_warning = db.Column(db.Boolean, nullable=False, default=False)
    injection_flags = db.Column(db.JSON, nullable=False, default=list)
    lat = db.Column(db.Float, nullable=True)
    lng = db.Column(db.Float, nullable=True)
    rating = db.Column(db.Float, nullable=False, default=4.0, index=True)
    open_hours_raw = db.Column(db.String(32), nullable=False, default="10:00-23:00")
    is_open = db.Column(db.Boolean, nullable=False, default=True, index=True)
    timezone = db.Column(db.String(64), nullable=False, default="Asia/Kolkata")
    price_band = db.Column(db.Integer, nullable=False, default=2, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    dishes = db.relationship("Dish", back_populates="restaurant", cascade="all, delete-orphan")
    operating_hours = db.relationship(
        "RestaurantOperatingHours",
        back_populates="restaurant",
        cascade="all, delete-orphan",
    )


class RestaurantOperatingHours(db.Model):
    __tablename__ = "restaurant_operating_hours"
    __table_args__ = (
        db.UniqueConstraint("restaurant_id", "day_of_week", name="uq_rest_day_hours"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    restaurant_id = db.Column(
        db.String(16),
        db.ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    day_of_week = db.Column(db.Integer, nullable=False)  # 0=Mon .. 6=Sun
    open_time = db.Column(db.String(8), nullable=False)  # "HH:MM"
    close_time = db.Column(db.String(8), nullable=False)  # "HH:MM"
    is_closed = db.Column(db.Boolean, nullable=False, default=False)
    timezone = db.Column(db.String(64), nullable=False, default="Asia/Kolkata")

    restaurant = db.relationship("Restaurant", back_populates="operating_hours")
