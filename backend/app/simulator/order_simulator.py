"""DB-backed background order lifecycle simulator.

Transitions:
  PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
"""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta, timezone

from flask import Flask
from sqlalchemy import update

from app.extensions import db
from app.models.order import Order, OrderStatusHistory

logger = logging.getLogger(__name__)

NEXT_STATUS: dict[str, tuple[str, str]] = {
    "PLACED": ("ACCEPTED", "Restaurant accepted your order."),
    "ACCEPTED": ("PREPARING", "Chef has started preparing your dishes."),
    "PREPARING": ("OUT_FOR_DELIVERY", "Delivery partner picked up your order and is on the way."),
    "OUT_FOR_DELIVERY": ("DELIVERED", "Order delivered. Enjoy your meal!"),
}


def advance_due_orders(app: Flask, now: datetime | None = None) -> int:
    """Advance all non-terminal orders whose next_transition_at <= now. Returns transition count."""
    ts = now or datetime.now(timezone.utc)
    step_seconds = float(app.config.get("SIMULATOR_STEP_SECONDS", 10.0))
    transitioned = 0

    with app.app_context():
        due_orders = (
            Order.query.filter(
                Order.status.in_(list(NEXT_STATUS.keys())),
                Order.next_transition_at.isnot(None),
                Order.next_transition_at <= ts,
            )
            .all()
        )
        for order in due_orders:
            next_info = NEXT_STATUS.get(order.status)
            if not next_info:
                continue
            new_status, note = next_info
            next_at = None if new_status == "DELIVERED" else ts + timedelta(seconds=step_seconds)

            # Conditional update avoids racing with cancel_order or another worker
            stmt = (
                update(Order)
                .where(Order.id == order.id, Order.status == order.status)
                .values(status=new_status, next_transition_at=next_at, updated_at=ts)
            )
            res = db.session.execute(stmt)
            if res.rowcount == 1:
                db.session.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        status=new_status,
                        note=note,
                        timestamp=ts,
                    )
                )
                transitioned += 1
        if transitioned:
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
                logger.exception("Failed committing simulated order transitions.")
                return 0
    return transitioned


class OrderLifecycleSimulator:
    """Lightweight daemon thread polling DB for due order status transitions."""

    def __init__(self, app: Flask) -> None:
        self.app = app
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop, name="twiggy-order-simulator", daemon=True
        )
        self._thread.start()
        logger.info("Order lifecycle simulator started.")

    def stop(self) -> None:
        self._stop_event.set()

    def _run_loop(self) -> None:
        poll_interval = max(0.2, min(2.0, float(self.app.config.get("SIMULATOR_STEP_SECONDS", 10.0)) / 3.0))
        while not self._stop_event.wait(poll_interval):
            try:
                advance_due_orders(self.app)
            except Exception:
                logger.exception("Error inside order lifecycle simulator loop.")
