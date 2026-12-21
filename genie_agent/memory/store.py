"""Conversation memory store backed by Flask API (strictly per-user isolated)."""

from __future__ import annotations

import os
from typing import Any

import httpx


def _api_url() -> str:
    return os.getenv("TWIGGY_API_URL", "http://localhost:8000").rstrip("/")


_store_client: httpx.Client | None = None


def _get_store_client() -> httpx.Client:
    global _store_client
    if _store_client is None or _store_client.is_closed:
        _store_client = httpx.Client(timeout=30.0, trust_env=False, verify=False)
    return _store_client


class ConversationStore:
    def __init__(self, bearer_token: str) -> None:
        self.headers = {"Authorization": f"Bearer {bearer_token}", "Content-Type": "application/json"}

    def get_user_me(self) -> dict[str, Any]:
        resp = _get_store_client().get(f"{_api_url()}/api/auth/me", headers=self.headers)
        resp.raise_for_status()
        return resp.json()

    def load_or_create_conversation(self, conversation_id: str | None = None, title: str = "New Genie Order") -> dict[str, Any]:
        client = _get_store_client()
        if conversation_id:
            resp = client.get(f"{_api_url()}/api/conversations/{conversation_id}", headers=self.headers)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in (403, 401):
                resp.raise_for_status()
        resp = client.post(
            f"{_api_url()}/api/conversations",
            headers=self.headers,
            json={"title": title[:120], "context": {}},
        )
        resp.raise_for_status()
        return resp.json()

    def save_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        tool_trace: list[dict[str, Any]] | None = None,
        metadata: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
    ) -> None:
        body: dict[str, Any] = {
            "role": role,
            "content": content,
            "tool_trace": tool_trace,
            "metadata": metadata,
        }
        if context is not None:
            body["context"] = context
        try:
            _get_store_client().post(
                f"{_api_url()}/api/conversations/{conversation_id}/messages",
                headers=self.headers,
                json=body,
            )
        except httpx.HTTPError:
            pass

    def remove_cart_item(self, item_id: str) -> dict[str, Any] | None:
        resp = _get_store_client().delete(f"{_api_url()}/api/cart/items/{item_id}", headers=self.headers)
        return resp.json() if resp.status_code < 400 else None

    def update_cart_item(self, item_id: str, quantity: int) -> dict[str, Any] | None:
        resp = _get_store_client().patch(
            f"{_api_url()}/api/cart/items/{item_id}",
            headers=self.headers,
            json={"quantity": quantity},
        )
        return resp.json() if resp.status_code < 400 else None
