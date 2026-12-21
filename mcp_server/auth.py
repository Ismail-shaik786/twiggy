"""Bearer-token authentication middleware and request ContextVars for MCP."""

from __future__ import annotations

import os
from contextvars import ContextVar
from typing import Any

import httpx
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

current_bearer_token: ContextVar[str | None] = ContextVar("current_bearer_token", default=None)
current_user_context: ContextVar[dict[str, Any] | None] = ContextVar(
    "current_user_context", default=None
)

TWIGGY_API_URL = os.getenv("TWIGGY_API_URL", "http://localhost:8000").rstrip("/")

_auth_http_client: httpx.AsyncClient | None = None


def _get_auth_client() -> httpx.AsyncClient:
    global _auth_http_client
    if _auth_http_client is None or _auth_http_client.is_closed:
        _auth_http_client = httpx.AsyncClient(timeout=10.0, trust_env=False)
    return _auth_http_client


def get_api_base_url() -> str:
    return os.getenv("TWIGGY_API_URL", TWIGGY_API_URL).rstrip("/")


def get_bearer_token() -> str:
    token = current_bearer_token.get()
    if not token:
        raise PermissionError("Missing authenticated Bearer token in MCP request context.")
    return token


def get_authenticated_user() -> dict[str, Any]:
    user = current_user_context.get()
    if not user:
        raise PermissionError("Missing authenticated user identity in MCP request context.")
    return user


async def verify_bearer_token_with_api(token: str) -> dict[str, Any] | None:
    """Validate token live against Flask Commerce API /api/auth/me.

    Live verification ensures revoked/expired/forged tokens are rejected immediately.
    """
    api_url = get_api_base_url()
    try:
        client = _get_auth_client()
        resp = await client.get(
            f"{api_url}/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        if resp.status_code == 200:
            return resp.json()
        return None
    except httpx.HTTPError:
        return None


class BearerAuthMiddleware(BaseHTTPMiddleware):
    """Enforce Authorization: Bearer <token> on /mcp while leaving /health public."""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if request.method == "OPTIONS" or path in ("/health", "/ready"):
            return await call_next(request)

        if path.startswith("/mcp"):
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                return JSONResponse(
                    {
                        "error": "Authorization: Bearer <token> header is required to access /mcp.",
                        "code": "UNAUTHORIZED",
                    },
                    status_code=401,
                    headers={"WWW-Authenticate": 'Bearer realm="twiggy-mcp"'},
                )
            token = auth_header[len("Bearer ") :].strip()
            if not token:
                return JSONResponse(
                    {"error": "Empty Bearer token.", "code": "UNAUTHORIZED"},
                    status_code=401,
                    headers={"WWW-Authenticate": 'Bearer realm="twiggy-mcp"'},
                )

            user_data = await verify_bearer_token_with_api(token)
            if not user_data:
                return JSONResponse(
                    {"error": "Invalid, expired, or revoked Bearer token.", "code": "TOKEN_INVALID"},
                    status_code=401,
                    headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
                )

            tok_reset = current_bearer_token.set(token)
            usr_reset = current_user_context.set(user_data)
            try:
                return await call_next(request)
            finally:
                current_bearer_token.reset(tok_reset)
                current_user_context.reset(usr_reset)

        return await call_next(request)
