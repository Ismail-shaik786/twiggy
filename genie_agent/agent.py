"""Unified Genie Agent orchestrator supporting LLM tool calling and deterministic fallback."""

from __future__ import annotations

import json
import os
import time
from typing import Any, Callable, Generator

from genie_agent.deterministic_engine import run_deterministic_turn
from genie_agent.llm_providers import call_llm, resolve_provider_config
from genie_agent.mcp_client import TwiggyMCPClient
from genie_agent.memory.store import ConversationStore
from genie_agent.prompts.system_prompt import build_system_prompt


class GenieAgent:
    def __init__(
        self,
        bearer_token: str,
        *,
        mcp_url: str | None = None,
        provider_override: str | None = None,
    ) -> None:
        self.bearer_token = bearer_token
        self.mcp = TwiggyMCPClient(bearer_token=bearer_token, mcp_url=mcp_url)
        self.store = ConversationStore(bearer_token=bearer_token)
        self.llm_cfg = resolve_provider_config()
        if provider_override == "deterministic":
            self.llm_cfg = {"provider": "deterministic", "model": "rule-nlp-v1", "api_key": None, "mode": "deterministic"}

    @property
    def mode(self) -> str:
        return self.llm_cfg["mode"]

    def _run_llm_turn(
        self,
        user_text: str,
        user_profile: dict[str, Any],
        history: list[dict[str, Any]],
        context: dict[str, Any],
        emit: Callable[[str, dict[str, Any]], None],
    ) -> dict[str, Any]:
        mcp_tools = self.mcp.list_tools()
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": build_system_prompt(user_profile)}
        ]
        for h in history[-8:]:
            if h.get("role") in ("user", "assistant") and h.get("content"):
                messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": user_text})

        tool_trace: list[dict[str, Any]] = []
        total_cost = 0.0
        total_tokens = 0
        latest_preview = None
        latest_cart = None
        latest_order = None
        ctx = dict(context or {})

        for _step in range(8):
            resp = call_llm(
                self.llm_cfg,
                messages,
                mcp_tools,
                temperature=float(os.getenv("LLM_TEMPERATURE", "0.2")),
            )
            total_cost += resp.estimated_cost_usd
            total_tokens += resp.prompt_tokens + resp.completion_tokens

            if not resp.tool_calls:
                return {
                    "reply": resp.content or "Done!",
                    "context": ctx,
                    "tool_trace": tool_trace,
                    "preview": latest_preview,
                    "cart": latest_cart,
                    "order": latest_order,
                    "confirmation_required": bool(latest_preview),
                    "estimated_cost_usd": round(total_cost, 6),
                    "total_tokens": total_tokens,
                }

            assistant_msg: dict[str, Any] = {
                "role": "assistant",
                "content": resp.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                    }
                    for tc in resp.tool_calls
                ],
            }
            if isinstance(resp.raw_message, dict) and resp.raw_message.get("gemini_parts"):
                assistant_msg["gemini_parts"] = resp.raw_message["gemini_parts"]
            messages.append(assistant_msg)

            for tc in resp.tool_calls:
                emit("tool_start", {"tool": tc.name, "arguments": tc.arguments})
                tr = self.mcp.call_tool(tc.name, tc.arguments)
                tool_trace.append(tr)
                emit("tool_result" if tr["ok"] else "tool_error", tr)

                if tc.name in ("view_cart",) and tr["ok"]:
                    latest_cart = tr["result"]
                    emit("cart_update", latest_cart)
                elif tc.name == "add_to_cart" and tr["ok"]:
                    latest_cart = tr["result"].get("cart")
                    if latest_cart:
                        emit("cart_update", latest_cart)
                elif tc.name == "preview_order" and tr["ok"]:
                    latest_preview = tr["result"]
                    ctx["pending_confirmation_id"] = latest_preview.get("confirmation_id")
                    ctx["pending_high_value"] = latest_preview.get("requires_high_value_confirm", False)
                    emit("confirmation_required", latest_preview)
                elif tc.name == "place_order" and tr["ok"]:
                    latest_order = tr["result"]
                    ctx.pop("pending_confirmation_id", None)
                    ctx["last_order_id"] = latest_order.get("order_id")
                    emit("cart_update", {"items": [], "total": 0, "item_count": 0})

                raw_result = json.dumps(tr["result"])
                if len(raw_result) > 16000:
                    if isinstance(tr["result"], dict):
                        compact = dict(tr["result"])
                        for list_key in ("restaurants", "dishes", "items", "results"):
                            if isinstance(compact.get(list_key), list) and len(compact[list_key]) > 10:
                                compact[list_key] = compact[list_key][:10]
                                compact["truncated"] = True
                        raw_result = json.dumps(compact)
                    if len(raw_result) > 16000:
                        raw_result = json.dumps({"truncated": True, "preview": raw_result[:15500]})

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tc.name,
                        "content": raw_result,
                    }
                )

        return {
            "reply": "I hit the step limit while coordinating tools. Please check your cart or rephrase your request.",
            "context": ctx,
            "tool_trace": tool_trace,
            "estimated_cost_usd": round(total_cost, 6),
            "total_tokens": total_tokens,
        }

    def stream_turn(
        self,
        user_text: str,
        *,
        conversation_id: str | None = None,
        persist: bool = True,
    ) -> Generator[tuple[str, dict[str, Any]], None, None]:
        t0 = time.perf_counter()
        events_buffer: list[tuple[str, dict[str, Any]]] = []

        def emit(event_name: str, data: dict[str, Any]) -> None:
            events_buffer.append((event_name, data))

        yield ("status", {"stage": "resolving_user", "mode": self.mode})
        user_data = self.store.get_user_me()
        profile = user_data.get("profile") or {}
        conv_context: dict[str, Any] = {}
        history: list[dict[str, Any]] = []
        active_conv_id = conversation_id

        if persist:
            conv = self.store.load_or_create_conversation(conversation_id, title=user_text[:60])
            active_conv_id = conv["id"]
            conv_context = conv.get("context") or {}
            history = conv.get("messages") or []
            self.store.save_message(active_conv_id, "user", user_text)

        yield ("status", {"stage": "thinking", "conversation_id": active_conv_id, "mode": self.mode})

        if self.llm_cfg["provider"] == "deterministic":
            result = run_deterministic_turn(user_text, self.mcp, profile, conv_context, emit)
        else:
            try:
                result = self._run_llm_turn(user_text, profile, history, conv_context, emit)
            except Exception as exc:
                emit("tool_error", {"tool": "llm_provider", "error": str(exc)})
                result = {
                    "reply": f"The configured AI provider ({self.mode}) returned an error: {exc}. Please retry or switch to deterministic mode.",
                    "context": conv_context,
                    "tool_trace": [],
                    "error": str(exc),
                }

        for ev_name, ev_data in events_buffer:
            yield (ev_name, ev_data)

        reply_text = result.get("reply", "")
        # Stream reply in concise chunks for responsive UX
        words = reply_text.split(" ")
        chunk_size = 6
        for idx in range(0, len(words), chunk_size):
            chunk = " ".join(words[idx : idx + chunk_size])
            if idx + chunk_size < len(words):
                chunk += " "
            yield ("assistant_delta", {"delta": chunk})

        latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        result["conversation_id"] = active_conv_id
        result["mode"] = self.mode
        result["latency_ms"] = latency_ms

        if persist and active_conv_id:
            self.store.save_message(
                active_conv_id,
                "assistant",
                reply_text,
                tool_trace=result.get("tool_trace"),
                metadata={
                    "mode": self.mode,
                    "confirmation_required": result.get("confirmation_required", False),
                    "preview": result.get("preview"),
                    "order": result.get("order"),
                    "suggested_replies": result.get("suggested_replies"),
                    "latency_ms": latency_ms,
                },
                context=result.get("context"),
            )

        yield ("assistant_message", result)
        yield ("done", {"conversation_id": active_conv_id, "latency_ms": latency_ms, "mode": self.mode})

    def run_turn(
        self,
        user_text: str,
        *,
        conversation_id: str | None = None,
        persist: bool = True,
    ) -> dict[str, Any]:
        final: dict[str, Any] = {}
        for ev, data in self.stream_turn(user_text, conversation_id=conversation_id, persist=persist):
            if ev == "assistant_message":
                final = data
        return final
