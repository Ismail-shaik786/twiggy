"""Cart mutation schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class AddToCartSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)
    replace_cart: bool = False


class UpdateCartItemSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    quantity: int = Field(ge=0, le=50)
