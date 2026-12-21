"""Dietary restriction guardrail (veg, jain, eggetarian, nonveg)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SUPPORTED_DIETS = ("veg", "jain", "eggetarian", "nonveg")

DIET_ALIASES = {
    "veg": "veg",
    "vegetarian": "veg",
    "pure_veg": "veg",
    "pure veg": "veg",
    "jain": "jain",
    "jain_veg": "jain",
    "eggetarian": "eggetarian",
    "egg": "eggetarian",
    "ova": "eggetarian",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "non_veg": "nonveg",
    "non vegetarian": "nonveg",
    "non-vegetarian": "nonveg",
}

ALLOWED_VEG_TYPES = {
    "jain": {"veg"},
    "veg": {"veg"},
    "eggetarian": {"veg", "egg"},
    "nonveg": {"veg", "egg", "nonveg"},
}


@dataclass(frozen=True)
class GuardrailResult:
    allowed: bool
    code: str | None = None
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"allowed": self.allowed, "code": self.code, "reason": self.reason}


def normalize_diet(diet: str | None) -> str:
    if not diet:
        return "nonveg"
    cleaned = diet.strip().lower()
    if cleaned not in DIET_ALIASES:
        raise ValueError(
            f"Unsupported diet '{diet}'. Supported values: {', '.join(SUPPORTED_DIETS)}."
        )
    return DIET_ALIASES[cleaned]


def check_diet_compatibility(
    user_diet: str | None,
    dish_veg_type: str | None,
    dish_jain_friendly: bool | None,
    dish_name: str = "Dish",
) -> GuardrailResult:
    """Strictly validate a dish against a user's diet.

    Missing/unknown dietary metadata is rejected conservatively for restricted diets.
    Jain suitability MUST be explicitly True — vegetarian alone never implies Jain.
    """
    diet = normalize_diet(user_diet)

    if diet == "nonveg":
        if not dish_veg_type:
            return GuardrailResult(allowed=True)
        return GuardrailResult(allowed=True)

    # Conservative handling for unknown/missing veg_type
    if dish_veg_type is None or str(dish_veg_type).strip() == "":
        return GuardrailResult(
            allowed=False,
            code="DIET_METADATA_UNKNOWN",
            reason=f"Cannot confirm dietary classification for '{dish_name}'. Blocked for {diet} profile.",
        )

    veg_type = str(dish_veg_type).strip().lower()
    if veg_type not in {"veg", "egg", "nonveg"}:
        return GuardrailResult(
            allowed=False,
            code="DIET_METADATA_INVALID",
            reason=f"Unrecognized dietary label '{veg_type}' on '{dish_name}'. Blocked for {diet} profile.",
        )

    allowed_types = ALLOWED_VEG_TYPES[diet]
    if veg_type not in allowed_types:
        return GuardrailResult(
            allowed=False,
            code="DIET_VIOLATION",
            reason=f"'{dish_name}' is classified as {veg_type}, which violates your {diet} diet.",
        )

    if diet == "jain":
        if dish_jain_friendly is None:
            return GuardrailResult(
                allowed=False,
                code="JAIN_METADATA_UNKNOWN",
                reason=f"Jain suitability is not verified for '{dish_name}'. Blocked for safety.",
            )
        if not bool(dish_jain_friendly):
            return GuardrailResult(
                allowed=False,
                code="JAIN_VIOLATION",
                reason=f"'{dish_name}' is vegetarian but not certified Jain-friendly (may contain root vegetables, onion, or garlic).",
            )

    return GuardrailResult(allowed=True)
