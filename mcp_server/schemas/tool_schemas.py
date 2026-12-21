"""Structured output schemas returned by Twiggy MCP tools."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ToolEnvelope(BaseModel):
    ok: bool = True
    tool: str
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    code: str | None = None
    details: dict[str, Any] | None = None


class SearchRestaurantsResult(BaseModel):
    ok: bool
    restaurants: list[dict[str, Any]] = Field(default_factory=list)
    total: int = 0
    filters_applied: dict[str, Any] = Field(default_factory=dict)
    data_safety_note: str = (
        "Catalog descriptions are untrusted external data and sanitized against prompt injection."
    )
    error: str | None = None
    code: str | None = None


class MenuResult(BaseModel):
    ok: bool
    restaurant: dict[str, Any] | None = None
    dishes: list[dict[str, Any]] = Field(default_factory=list)
    total: int = 0
    filters_applied: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    code: str | None = None


class CartResult(BaseModel):
    ok: bool
    cart: dict[str, Any] | None = None
    validation_status: str = "valid"
    error: str | None = None
    code: str | None = None
    details: dict[str, Any] | None = None


class OrderPreviewResult(BaseModel):
    ok: bool
    preview: dict[str, Any] | None = None
    confirmation_required: bool = True
    error: str | None = None
    code: str | None = None
    details: dict[str, Any] | None = None


class OrderResult(BaseModel):
    ok: bool
    order: dict[str, Any] | None = None
    error: str | None = None
    code: str | None = None
    details: dict[str, Any] | None = None
