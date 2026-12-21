"""Dish and normalized DishAllergen models."""

from __future__ import annotations

from app.extensions import db
from app.models.user import utcnow


class Dish(db.Model):
    __tablename__ = "dishes"

    id = db.Column(db.String(16), primary_key=True)  # D0001..D3000 preserved verbatim
    restaurant_id = db.Column(
        db.String(16),
        db.ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = db.Column(db.String(200), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    ingredients = db.Column(db.JSON, nullable=False, default=list)
    veg_type = db.Column(db.String(16), nullable=True, index=True)  # veg, egg, nonveg (None => unknown)
    jain_friendly = db.Column(db.Boolean, nullable=True, index=True)  # None => unknown
    spice_level = db.Column(db.Integer, nullable=False, default=2, index=True)  # 0..5
    allergens_verified = db.Column(db.Boolean, nullable=False, default=True)
    cross_contamination_risks = db.Column(db.JSON, nullable=False, default=list)
    price = db.Column(db.Float, nullable=False, index=True)
    prep_minutes = db.Column(db.Integer, nullable=False, default=15, index=True)
    rating = db.Column(db.Float, nullable=False, default=4.0)
    is_available = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    restaurant = db.relationship("Restaurant", back_populates="dishes")
    allergen_entries = db.relationship(
        "DishAllergen", back_populates="dish", cascade="all, delete-orphan"
    )

    @property
    def allergen_list(self) -> list[str]:
        return sorted({entry.allergen for entry in self.allergen_entries})


class DishAllergen(db.Model):
    __tablename__ = "dish_allergens"
    __table_args__ = (
        db.UniqueConstraint("dish_id", "allergen", name="uq_dish_allergen"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    dish_id = db.Column(
        db.String(16),
        db.ForeignKey("dishes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    allergen = db.Column(db.String(64), nullable=False, index=True)
    source = db.Column(db.String(32), nullable=False, default="declared")

    dish = db.relationship("Dish", back_populates="allergen_entries")
