"""OrderConfirmation model for replay-safe, expiring order approval."""

from __future__ import annotations

from app.extensions import db
from app.models.user import utcnow


class OrderConfirmation(db.Model):
    __tablename__ = "order_confirmations"

    confirmation_id = db.Column(db.String(96), primary_key=True)
    user_id = db.Column(
        db.String(36),
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    cart_id = db.Column(
        db.String(36),
        db.ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    restaurant_id = db.Column(
        db.String(16), db.ForeignKey("restaurants.id", ondelete="RESTRICT"), nullable=False
    )
    cart_version = db.Column(db.Integer, nullable=False)
    cart_snapshot_hash = db.Column(db.String(64), nullable=False)
    cart_snapshot = db.Column(db.JSON, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    requires_high_value_confirm = db.Column(db.Boolean, nullable=False, default=False)
    address_snapshot = db.Column(db.JSON, nullable=False)
    eta_minutes = db.Column(db.Integer, nullable=True)
    eta_status = db.Column(db.String(32), nullable=False, default="estimated")
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    consumed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
