"""Configurable LLM provider layer (Gemini, OpenAI, Groq, OpenRouter, or deterministic)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

import httpx

# Approximate cost per 1M tokens (USD) for evaluation reporting
MODEL_PRICING_USD: dict[str, tuple[float, float]] = {
    "gemini-2.0-flash": (0.10, 0.40),
    "gpt-4o-mini": (0.15, 0.60),
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "openai/gpt-4o-mini": (0.15, 0.60),
}


@dataclass
class LLMToolCall:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMResponse:
    content: str
    tool_calls: list[LLMToolCall] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    estimated_cost_usd: float = 0.0
    raw_message: dict[str, Any] | None = None


def resolve_provider_config() -> dict[str, Any]:
    pref = os.getenv("LLM_PROVIDER", "auto").strip().lower()
    model_override = os.getenv("LLM_MODEL", "").strip()

    def _cfg(provider: str) -> dict[str, Any]:
        if provider == "gemini" and os.getenv("GEMINI_API_KEY"):
            return {
                "provider": "gemini",
                "model": model_override or "gemini-2.0-flash",
                "api_key": os.getenv("GEMINI_API_KEY"),
                "mode": f"llm:gemini:{model_override or 'gemini-2.0-flash'}",
            }
        if provider == "openai" and os.getenv("OPENAI_API_KEY"):
            return {
                "provider": "openai",
                "model": model_override or "gpt-4o-mini",
                "api_key": os.getenv("OPENAI_API_KEY"),
                "base_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
                "mode": f"llm:openai:{model_override or 'gpt-4o-mini'}",
            }
        if provider == "groq" and os.getenv("GROQ_API_KEY"):
            return {
                "provider": "groq",
                "model": model_override or "llama-3.3-70b-versatile",
                "api_key": os.getenv("GROQ_API_KEY"),
                "base_url": "https://api.groq.com/openai/v1",
                "mode": f"llm:groq:{model_override or 'llama-3.3-70b-versatile'}",
            }
        if provider == "openrouter" and os.getenv("OPENROUTER_API_KEY"):
            return {
                "provider": "openrouter",
                "model": model_override or "openai/gpt-4o-mini",
                "api_key": os.getenv("OPENROUTER_API_KEY"),
                "base_url": "https://openrouter.ai/api/v1",
                "mode": f"llm:openrouter:{model_override or 'openai/gpt-4o-mini'}",
            }
        return {"provider": "deterministic", "model": "rule-nlp-v1", "api_key": None, "mode": "deterministic"}

    if pref == "deterministic":
        return {"provider": "deterministic", "model": "rule-nlp-v1", "api_key": None, "mode": "deterministic"}
    if pref in ("gemini", "openai", "groq", "openrouter"):
        return _cfg(pref)
    # auto-detect first configured credential
    for candidate in ("gemini", "openai", "groq", "openrouter"):
        cfg = _cfg(candidate)
        if cfg["provider"] != "deterministic":
            return cfg
    return {"provider": "deterministic", "model": "rule-nlp-v1", "api_key": None, "mode": "deterministic"}


def _estimate_cost(model: str, prompt_toks: int, comp_toks: int) -> float:
    inp_rate, out_rate = MODEL_PRICING_USD.get(model, (0.20, 0.80))
    return round((prompt_toks * inp_rate + comp_toks * out_rate) / 1_000_000, 6)


def _mcp_tools_to_openai(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": t.get("inputSchema", {"type": "object", "properties": {}}),
            },
        }
        for t in tools
    ]


def _mcp_tools_to_gemini(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    decls = []
    for t in tools:
        schema = dict(t.get("inputSchema", {"type": "object", "properties": {}}))
        # Gemini REST dislikes JSON schema keys like additionalProperties / title / $defs
        def _clean(obj):
            if isinstance(obj, dict):
                out = {}
                for k, v in obj.items():
                    if k in ("additionalProperties", "title", "$defs", "default"):
                        continue
                    if k == "anyOf" and isinstance(v, list):
                        non_null = [x for x in v if not (isinstance(x, dict) and x.get("type") == "null")]
                        if non_null:
                            return _clean(non_null[0])
                    out[k] = _clean(v)
                return out
            if isinstance(obj, list):
                return [_clean(i) for i in obj]
            return obj

        decls.append(
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": _clean(schema),
            }
        )
    return [{"functionDeclarations": decls}]


def call_llm(
    cfg: dict[str, Any],
    messages: list[dict[str, Any]],
    mcp_tools: list[dict[str, Any]],
    temperature: float = 0.2,
) -> LLMResponse:
    provider = cfg["provider"]
    if provider in ("openai", "groq", "openrouter"):
        url = f"{cfg['base_url']}/chat/completions"
        headers = {
            "Authorization": f"Bearer {cfg['api_key']}",
            "Content-Type": "application/json",
        }
        body = {
            "model": cfg["model"],
            "messages": messages,
            "tools": _mcp_tools_to_openai(mcp_tools),
            "tool_choice": "auto",
            "temperature": temperature,
        }
        resp = httpx.post(url, headers=headers, json=body, timeout=45.0)
        resp.raise_for_status()
        data = resp.json()
        choice = data["choices"][0]["message"]
        calls: list[LLMToolCall] = []
        for tc in choice.get("tool_calls") or []:
            fn = tc.get("function", {})
            args_raw = fn.get("arguments") or "{}"
            try:
                args = json.loads(args_raw) if isinstance(args_raw, str) else dict(args_raw)
            except Exception:
                args = {}
            calls.append(LLMToolCall(id=tc.get("id", fn.get("name", "call")), name=fn["name"], arguments=args))
        usage = data.get("usage") or {}
        pt = int(usage.get("prompt_tokens", 0))
        ct = int(usage.get("completion_tokens", 0))
        return LLMResponse(
            content=choice.get("content") or "",
            tool_calls=calls,
            prompt_tokens=pt,
            completion_tokens=ct,
            estimated_cost_usd=_estimate_cost(cfg["model"], pt, ct),
            raw_message=choice,
        )

    if provider == "gemini":
        model = cfg["model"]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers = {
            "x-goog-api-key": cfg["api_key"],
            "Content-Type": "application/json",
        }
        sys_text = ""
        contents: list[dict[str, Any]] = []
        for msg in messages:
            role = msg["role"]
            if role == "system":
                sys_text += msg["content"] + "\n"
            elif role == "user":
                contents.append({"role": "user", "parts": [{"text": msg["content"]}]})
            elif role == "assistant":
                if msg.get("gemini_parts"):
                    contents.append({"role": "model", "parts": msg["gemini_parts"]})
                    continue
                parts: list[dict[str, Any]] = []
                if msg.get("content"):
                    parts.append({"text": msg["content"]})
                for tc in msg.get("tool_calls") or []:
                    fn = tc.get("function", {})
                    args = json.loads(fn["arguments"]) if isinstance(fn.get("arguments"), str) else (fn.get("arguments") or {})
                    parts.append({"functionCall": {"name": fn["name"], "args": args}})
                if parts:
                    contents.append({"role": "model", "parts": parts})
            elif role == "tool":
                raw_content = msg["content"]
                if isinstance(raw_content, str):
                    try:
                        parsed_resp = json.loads(raw_content)
                    except json.JSONDecodeError:
                        parsed_resp = {"raw": raw_content}
                else:
                    parsed_resp = raw_content
                if not isinstance(parsed_resp, dict):
                    parsed_resp = {"result": parsed_resp}
                fn_resp: dict[str, Any] = {
                    "name": msg.get("name", "tool"),
                    "response": parsed_resp,
                }
                tc_id = msg.get("tool_call_id")
                if tc_id and not str(tc_id).startswith("gemini_"):
                    fn_resp["id"] = tc_id
                fr_part = {"functionResponse": fn_resp}
                if contents and contents[-1]["role"] == "user" and all("functionResponse" in p for p in contents[-1]["parts"]):
                    contents[-1]["parts"].append(fr_part)
                else:
                    contents.append({"role": "user", "parts": [fr_part]})
        body: dict[str, Any] = {
            "contents": contents,
            "tools": _mcp_tools_to_gemini(mcp_tools),
            "generationConfig": {"temperature": temperature},
        }
        if sys_text:
            body["systemInstruction"] = {"parts": [{"text": sys_text.strip()}]}
        resp = httpx.post(url, headers=headers, json=body, timeout=45.0)
        resp.raise_for_status()
        data = resp.json()
        cand_parts = data["candidates"][0]["content"].get("parts", [])
        text_out = ""
        calls = []
        for idx, part in enumerate(cand_parts):
            if "text" in part and not part.get("thought"):
                text_out += part["text"]
            elif "functionCall" in part:
                fc = part["functionCall"]
                calls.append(
                    LLMToolCall(
                        id=fc.get("id") or f"gemini_{idx}_{fc['name']}",
                        name=fc["name"],
                        arguments=dict(fc.get("args") or {}),
                    )
                )
        usage = data.get("usageMetadata") or {}
        pt = int(usage.get("promptTokenCount", 0))
        ct = int(usage.get("candidatesTokenCount", 0))
        return LLMResponse(
            content=text_out.strip(),
            tool_calls=calls,
            prompt_tokens=pt,
            completion_tokens=ct,
            estimated_cost_usd=_estimate_cost(model, pt, ct),
            raw_message={"gemini_parts": cand_parts},
        )

    raise RuntimeError(f"Unsupported LLM provider: {provider}")
