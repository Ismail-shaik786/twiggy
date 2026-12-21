"""Official MCP Python SDK client over Streamable HTTP transport."""

from __future__ import annotations

import asyncio
import json
import os
import time
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


def get_mcp_url() -> str:
    return os.getenv("MCP_SERVER_URL", "http://localhost:8001/mcp")


def _extract_tool_payload(result: Any) -> dict[str, Any]:
    """Extract structured JSON dict from an MCP CallToolResult."""
    structured = getattr(result, "structuredContent", None)
    if isinstance(structured, dict):
        if "result" in structured and isinstance(structured["result"], dict) and len(structured) == 1:
            return structured["result"]
        return structured

    content = getattr(result, "content", None) or []
    for block in content:
        text = getattr(block, "text", None)
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
                return {"ok": not getattr(result, "isError", False), "data": parsed}
            except json.JSONDecodeError:
                return {"ok": not getattr(result, "isError", False), "message": text}
    return {"ok": not getattr(result, "isError", False)}


class TwiggyMCPClient:
    """Thin client calling the Remote Twiggy MCP Server using Caller Bearer auth."""

    def __init__(self, bearer_token: str, mcp_url: str | None = None) -> None:
        self.bearer_token = bearer_token
        self.mcp_url = mcp_url or get_mcp_url()

    def _make_http_client(self) -> httpx.AsyncClient:
        # Plain local/internal HTTP without loading OS proxy/cert bundles repeatedly
        is_https = self.mcp_url.lower().startswith("https://")
        return httpx.AsyncClient(
            headers={"Authorization": f"Bearer {self.bearer_token}"},
            timeout=httpx.Timeout(30.0, read=60.0),
            trust_env=is_https,
            verify=True if is_https else False,
        )

    async def list_tools_async(self) -> list[dict[str, Any]]:
        async with self._make_http_client() as http_client:
            async with streamable_http_client(self.mcp_url, http_client=http_client) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools_resp = await session.list_tools()
                    return [
                        {
                            "name": t.name,
                            "description": t.description or "",
                            "inputSchema": t.inputSchema or {"type": "object", "properties": {}},
                        }
                        for t in tools_resp.tools
                    ]

    async def call_tool_async(self, tool_name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        clean_args = {k: v for k, v in (arguments or {}).items() if v is not None}
        t0 = time.perf_counter()
        try:
            async with self._make_http_client() as http_client:
                async with streamable_http_client(self.mcp_url, http_client=http_client) as (read, write, _):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        result = await session.call_tool(tool_name, clean_args)
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            payload = _extract_tool_payload(result)
            if getattr(result, "isError", False) and payload.get("ok") is not False:
                payload["ok"] = False
            return {
                "tool": tool_name,
                "arguments": clean_args,
                "latency_ms": latency_ms,
                "ok": bool(payload.get("ok", True)),
                "result": payload,
            }
        except Exception as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            return {
                "tool": tool_name,
                "arguments": clean_args,
                "latency_ms": latency_ms,
                "ok": False,
                "result": {"ok": False, "error": str(exc), "code": "MCP_TRANSPORT_ERROR"},
            }

    def list_tools(self) -> list[dict[str, Any]]:
        return asyncio.run(self.list_tools_async())

    def call_tool(self, tool_name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        return asyncio.run(self.call_tool_async(tool_name, arguments))
