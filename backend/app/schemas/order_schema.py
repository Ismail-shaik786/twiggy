"""Order preview, placement, and cancellation schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class PreviewOrderSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    address_id: str | None = Field(default=None, max_length=36)


class PlaceOrderSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    confirmation_id: str = Field(min_length=16, max_length=96)
    high_value_confirmed: bool = False


class CancelOrderSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reason: str = Field(default="Cancelled by customer", min_length=1, max_length=300)
