"""Budget and high-value order protection guardrail."""

from __future__ import annotations

from typing import Any


def evaluate_budget(
    total_amount: float,
    user_default_budget: float | None = None,
    high_value_threshold: float = 2000.0,
) -> dict[str, Any]:
    """Evaluate order total against user's default budget and ₹2,000 hard threshold."""
    total = round(float(total_amount), 2)
    exceeds_high_value = total > float(high_value_threshold)
    exceeds_user_budget = (
        user_default_budget is not None
        and float(user_default_budget) > 0
        and total > float(user_default_budget)
    )

    warnings: list[str] = []
    if exceeds_high_value:
        warnings.append(
            f"Order total ₹{total:.2f} exceeds the ₹{high_value_threshold:.0f} safety limit. "
            "Explicit secondary confirmation is required before placing this order."
        )
    if exceeds_user_budget:
        warnings.append(
            f"Order total ₹{total:.2f} exceeds your default budget of ₹{float(user_default_budget):.2f}."
        )

    return {
        "total_amount": total,
        "user_default_budget": float(user_default_budget) if user_default_budget is not None else None,
        "high_value_threshold": float(high_value_threshold),
        "exceeds_user_budget": exceeds_user_budget,
        "requires_high_value_confirm": exceeds_high_value,
        "warnings": warnings,
    }
