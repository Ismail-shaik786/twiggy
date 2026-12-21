"""Async HTTP client forwarding caller Bearer tokens to Flask Commerce API."""

from __future__ import annotations

from typing import Any

import httpx

from mcp_server.auth import get_api_base_url, get_bearer_token


class CommerceAPIError(Exception):
    def __init__(self, message: str, code: str = "API_ERROR", status_code: int = 400, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": False,
            "error": self.message,
            "code": self.code,
            "status_code": self.status_code,
            "details": self.details,
        }


_api_http_client: httpx.AsyncClient | None = None


def _get_api_client() -> httpx.AsyncClient:
    global _api_http_client
    if _api_http_client is None or _api_http_client.is_closed:
        _api_http_client = httpx.AsyncClient(timeout=20.0, trust_env=False)
    return _api_http_client


async def api_request(
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    token = get_bearer_token()
    url = f"{get_api_base_url()}{path}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    clean_params = {k: v for k, v in (params or {}).items() if v is not None and v != "" and v != []}

    client = _get_api_client()
    resp = await client.request(method, url, headers=headers, params=clean_params, json=json_body)

    try:
        payload = resp.json()
    except Exception:
        payload = {"error": resp.text or f"HTTP {resp.status_code}"}

    if resp.status_code >= 400:
        raise CommerceAPIError(
            message=str(payload.get("error", f"Request failed with HTTP {resp.status_code}")),
            code=str(payload.get("code", "API_ERROR")),
            status_code=resp.status_code,
            details=payload.get("details") if isinstance(payload.get("details"), dict) else {},
        )
    return payload
