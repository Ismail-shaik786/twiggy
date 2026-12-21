"""Export all ORM models so Alembic and SQLAlchemy detect every table."""

from app.models.cart import Cart, CartItem
from app.models.confirmation import OrderConfirmation
from app.models.conversation import (
    Conversation,
    ConversationMessage,
    EvaluationResult,
    EvaluationRun,
)
from app.models.dish import Dish, DishAllergen
from app.models.order import CANCELLABLE_STATUSES, ORDER_STATUSES, Order, OrderItem, OrderStatusHistory
from app.models.profile import Address, UserPreference, UserProfile
from app.models.restaurant import Restaurant, RestaurantOperatingHours
from app.models.user import AuditLog, RevokedToken, User

__all__ = [
    "User",
    "RevokedToken",
    "AuditLog",
    "UserProfile",
    "Address",
    "UserPreference",
    "Restaurant",
    "RestaurantOperatingHours",
    "Dish",
    "DishAllergen",
    "Cart",
    "CartItem",
    "Order",
    "OrderItem",
    "OrderStatusHistory",
    "ORDER_STATUSES",
    "CANCELLABLE_STATUSES",
    "OrderConfirmation",
    "Conversation",
    "ConversationMessage",
    "EvaluationRun",
    "EvaluationResult",
]
