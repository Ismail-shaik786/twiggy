"""User profile, address, and preference schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.guardrails.allergens import normalize_allergens
from app.guardrails.dietary import normalize_diet


class ProfileUpdateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=32)
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None
    allergens: list[str] | None = None
    city: str | None = Field(default=None, min_length=1, max_length=80)
    default_budget: float | None = Field(default=None, gt=0, le=100000)
    preferred_spice_level: int | None = Field(default=None, ge=0, le=5)
    usual_restaurant_id: str | None = Field(default=None, max_length=16)

    @field_validator("diet", mode="before")
    @classmethod
    def _norm_diet(cls, v):
        return normalize_diet(v) if v is not None else None

    @field_validator("allergens", mode="before")
    @classmethod
    def _norm_allergens(cls, v):
        return normalize_allergens(v) if v is not None else None


class AddressCreateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    label: str = Field(default="Home", min_length=1, max_length=64)
    line1: str = Field(min_length=2, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=1, max_length=80)
    pincode: str | None = Field(default=None, max_length=16)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    is_default: bool = False


class AddressUpdateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    label: str | None = Field(default=None, min_length=1, max_length=64)
    line1: str | None = Field(default=None, min_length=2, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, min_length=1, max_length=80)
    pincode: str | None = Field(default=None, max_length=16)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    is_default: bool | None = None


class PreferenceUpdateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    favorite_cuisines: list[str] | None = None
    max_eta_minutes: int | None = Field(default=None, ge=5, le=180)
    avoid_cross_contamination: bool | None = None
    notify_order_updates: bool | None = None
