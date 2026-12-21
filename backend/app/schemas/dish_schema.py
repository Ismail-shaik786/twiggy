"""Dish query validation schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class DishFilterParams(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    q: str | None = None
    city: str | None = None
    restaurant_id: str | None = None
    diet: str | None = None
    veg_only: bool | None = None
    jain_only: bool | None = None
    excluded_allergens: list[str] = Field(default_factory=list)
    min_price: float | None = Field(default=None, ge=0)
    max_price: float | None = Field(default=None, ge=0)
    spice_level: int | None = Field(default=None, ge=0, le=5)
    min_spice_level: int | None = Field(default=None, ge=0, le=5)
    max_spice_level: int | None = Field(default=None, ge=0, le=5)
    max_prep_minutes: int | None = Field(default=None, ge=1, le=180)
    available_only: bool = True
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)
