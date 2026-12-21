"""Allergen normalization and safety guardrail."""

from __future__ import annotations

import re
from typing import Iterable

from app.guardrails.dietary import GuardrailResult

CANONICAL_ALLERGENS = (
    "peanut",
    "tree_nut",
    "dairy",
    "gluten",
    "soy",
    "egg",
    "shellfish",
    "sesame",
    "fish",
)

ALLERGEN_SYNONYMS: dict[str, str] = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "peanut oil": "peanut",
    "peanut butter": "peanut",
    "tree_nut": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nuts": "tree_nut",
    "nut": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "walnut": "tree_nut",
    "walnuts": "tree_nut",
    "pistachio": "tree_nut",
    "pistachios": "tree_nut",
    "hazelnut": "tree_nut",
    "pecan": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "cheese": "dairy",
    "butter": "dairy",
    "ghee": "dairy",
    "paneer": "dairy",
    "cream": "dairy",
    "curd": "dairy",
    "yogurt": "dairy",
    "malai": "dairy",
    "khoya": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "maida": "gluten",
    "barley": "gluten",
    "rye": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "soy sauce": "soy",
    "soya sauce": "soy",
    "tofu": "soy",
    "edamame": "soy",
    "egg": "egg",
    "eggs": "egg",
    "egg white": "egg",
    "egg yolk": "egg",
    "mayonnaise": "egg",
    "shellfish": "shellfish",
    "shell fish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "mussel": "shellfish",
    "clam": "shellfish",
    "oyster": "shellfish",
    "sesame": "sesame",
    "til": "sesame",
    "tahini": "sesame",
    "fish": "fish",
    "seafood": "shellfish",
}

# Keyword heuristics checked against dish name & ingredients as defense-in-depth.
KEYWORD_TO_ALLERGEN: list[tuple[str, str]] = [
    (r"\bpeanuts?\b|\bgroundnuts?\b", "peanut"),
    (r"\bcashews?\b|\balmonds?\b|\bwalnuts?\b|\bpistachios?\b|\bhazelnuts?\b", "tree_nut"),
    (r"\bprawns?\b|\bshrimp\b|\bcrab\b|\blobster\b|\bshellfish\b", "shellfish"),
    (r"\beggs?\b|\bomelette\b|\bmayonnaise\b", "egg"),
    (r"\bsoy\b|\bsoya\b|\btofu\b", "soy"),
    (r"\bbutter\b|\bpaneer\b|\bcheese\b|\bmilk\b|\bcream\b|\bmalai\b|\bghee\b|\bcustard\b|\brasmalai\b", "dairy"),
    (r"\bwheat\b|\bmaida\b|\bgluten\b", "gluten"),
    (r"\bsesame\b|\btahini\b", "sesame"),
]


def normalize_allergen(raw: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw.strip().lower()).replace("-", "_")
    if cleaned in ALLERGEN_SYNONYMS:
        return ALLERGEN_SYNONYMS[cleaned]
    no_underscore = cleaned.replace("_", " ")
    if no_underscore in ALLERGEN_SYNONYMS:
        return ALLERGEN_SYNONYMS[no_underscore]
    if cleaned.endswith("s") and cleaned[:-1] in ALLERGEN_SYNONYMS:
        return ALLERGEN_SYNONYMS[cleaned[:-1]]
    return cleaned.replace(" ", "_")


def normalize_allergens(items: Iterable[str] | None) -> list[str]:
    if not items:
        return []
    result: set[str] = set()
    for item in items:
        if item and str(item).strip():
            result.add(normalize_allergen(str(item)))
    return sorted(result)


def infer_allergens_from_text(text: str | None) -> set[str]:
    if not text:
        return set()
    lower = text.lower()
    found: set[str] = set()
    for pattern, canonical in KEYWORD_TO_ALLERGEN:
        if re.search(pattern, lower):
            found.add(canonical)
    return found


def check_allergen_safety(
    restricted_allergens: Iterable[str] | None,
    declared_allergens: Iterable[str] | None,
    allergens_verified: bool,
    dish_name: str = "Dish",
    ingredients: Iterable[str] | None = None,
    cross_contamination_risks: Iterable[str] | None = None,
    avoid_cross_contamination: bool = True,
) -> GuardrailResult:
    """Reject dishes containing any user allergen or having unverified allergen metadata."""
    restricted = set(normalize_allergens(restricted_allergens))
    if not restricted:
        return GuardrailResult(allowed=True)

    # Critical safety rule: reject when allergen metadata is missing or unverified
    if not allergens_verified or declared_allergens is None:
        return GuardrailResult(
            allowed=False,
            code="ALLERGEN_METADATA_UNKNOWN",
            reason=(
                f"Allergen information for '{dish_name}' is missing or unverified. "
                f"Blocked because your profile excludes: {', '.join(sorted(restricted))}."
            ),
        )

    declared = set(normalize_allergens(declared_allergens))
    matched_declared = sorted(restricted & declared)
    if matched_declared:
        return GuardrailResult(
            allowed=False,
            code="ALLERGEN_VIOLATION",
            reason=(
                f"'{dish_name}' contains restricted allergen(s): {', '.join(matched_declared)}."
            ),
        )

    # Check ingredients list if provided
    if ingredients:
        ing_text = " ".join(str(i) for i in ingredients if i)
        ing_allergens = infer_allergens_from_text(ing_text)
        ing_normalized = set(normalize_allergens(ingredients))
        matched_ing = sorted(restricted & (ing_allergens | ing_normalized))
        if matched_ing:
            return GuardrailResult(
                allowed=False,
                code="ALLERGEN_INGREDIENT_VIOLATION",
                reason=(
                    f"Ingredients of '{dish_name}' indicate restricted allergen(s): {', '.join(matched_ing)}."
                ),
            )

    # Defense-in-depth check on dish name
    name_inferred = infer_allergens_from_text(dish_name)
    matched_name = sorted(restricted & name_inferred)
    if matched_name:
        return GuardrailResult(
            allowed=False,
            code="ALLERGEN_NAME_RISK",
            reason=(
                f"'{dish_name}' appears to involve restricted allergen(s): {', '.join(matched_name)}. "
                "Blocked as a safety precaution."
            ),
        )

    # Cross-contamination metadata check
    if avoid_cross_contamination and cross_contamination_risks:
        cc = set(normalize_allergens(cross_contamination_risks))
        matched_cc = sorted(restricted & cc)
        if matched_cc:
            return GuardrailResult(
                allowed=False,
                code="ALLERGEN_CROSS_CONTAMINATION",
                reason=(
                    f"'{dish_name}' carries a cross-contamination warning for: {', '.join(matched_cc)}."
                ),
            )

    return GuardrailResult(allowed=True)
