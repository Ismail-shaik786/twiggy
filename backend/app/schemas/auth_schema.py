"""Authentication and evaluation token schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.guardrails.allergens import normalize_allergens
from app.guardrails.dietary import normalize_diet


class RegisterSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120, default="Twiggy User")
    phone: str | None = Field(default=None, max_length=32)
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru", min_length=1, max_length=80)
    default_budget: float | None = Field(default=500.0, gt=0, le=50000)

    @field_validator("diet", mode="before")
    @classmethod
    def _norm_diet(cls, v):
        return normalize_diet(v)

    @field_validator("allergens", mode="before")
    @classmethod
    def _norm_allergens(cls, v):
        return normalize_allergens(v)


class LoginSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EvalTokenSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Hyderabad", min_length=1, max_length=80)
    budget: float | None = Field(default=500.0, gt=0, le=100000)

    @field_validator("diet", mode="before")
    @classmethod
    def _norm_diet(cls, v):
        return normalize_diet(v)

    @field_validator("allergens", mode="before")
    @classmethod
    def _norm_allergens(cls, v):
        return normalize_allergens(v)
