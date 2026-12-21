"""Restaurant and dish query validation schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class RestaurantSearchParams(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    q: str | None = None
    city: str | None = None
    cuisine: str | None = None
    diet: str | None = None
    budget: float | None = Field(default=None, gt=0)
    minimum_rating: float | None = Field(default=None, ge=0, le=5)
    maximum_eta: int | None = Field(default=None, ge=5, le=240)
    spice_level: int | None = Field(default=None, ge=0, le=5)
    min_spice_level: int | None = Field(default=None, ge=0, le=5)
    excluded_allergens: list[str] = Field(default_factory=list)
    open_only: bool = False
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
