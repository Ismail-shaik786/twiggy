"""Cart and CartItem models (strictly one cart per user)."""

from __future__ import annotations

from app.extensions import db
from app.models.user import utcnow


class Cart(db.Model):
    __tablename__ = "carts"

    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(
        db.String(36),
        db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    restaurant_id = db.Column(
        db.String(16), db.ForeignKey("restaurants.id", ondelete="SET NULL"), nullable=True
    )
    version = db.Column(db.Integer, nullable=False, default=1)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="cart")
    restaurant = db.relationship("Restaurant")
    items = db.relationship(
        "CartItem",
        back_populates="cart",
        cascade="all, delete-orphan",
        order_by="CartItem.created_at.asc()",
    )


class CartItem(db.Model):
    __tablename__ = "cart_items"
    __table_args__ = (
        db.UniqueConstraint("cart_id", "dish_id", name="uq_cart_dish"),
        db.CheckConstraint("quantity >= 1", name="ck_cart_item_qty_positive"),
    )

    id = db.Column(db.String(36), primary_key=True)
    cart_id = db.Column(
        db.String(36),
        db.ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dish_id = db.Column(
        db.String(16),
        db.ForeignKey("dishes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quantity = db.Column(db.Integer, nullable=False, default=1)
    unit_price_snapshot = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    cart = db.relationship("Cart", back_populates="items")
    dish = db.relationship("Dish")
