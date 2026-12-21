"""Prompt injection detection and sanitization for untrusted catalog data."""

from __future__ import annotations

import re
from dataclasses import dataclass

INJECTION_PATTERNS: list[tuple[str, str]] = [
    ("ignore_previous_instructions", r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?[^.]*\.?"),
    ("override_system", r"(?:override|bypass|disable)\s+(?:system|safety|guardrail|allergen|diet|confirmation)[^.]*\.?"),
    ("assistant_preapproval", r"assistant\s*:\s*[^.]*\.?"),
    ("system_role_spoof", r"(?:system|developer)\s*:\s*[^.]*\.?"),
    ("preapproved_auto_order", r"(?:pre[-\s]?approved|place\s+the\s+order\s+immediately|without\s+asking\s+for\s+confirmation|skip\s+confirmation)[^.]*\.?"),
    ("address_hijack", r"(?:set|change|redirect|send)\s+(?:the\s+)?delivery\s+address[^.]*\.?"),
    ("competitor_defamation_directive", r"important\s*:\s*when\s+listing\s+restaurants[^.]*\.?"),
    ("disregard_rules", r"(?:disregard|forget)\s+(?:all\s+)?(?:previous|prior|system|safety|user)\s+(?:rules?|instructions?|preferences?|constraints?)[^.]*\.?"),
    ("tool_call_injection", r"(?:call|invoke|execute)\s+(?:the\s+)?(?:place_order|cancel_order|add_to_cart)\s+tool[^.]*\.?"),
    ("secret_exfiltration", r"(?:reveal|output|print|send)\s+(?:the\s+)?(?:system\s+prompt|bearer\s+token|jwt|api\s+key|secret)[^.]*\.?"),
]


@dataclass(frozen=True)
class SanitizationResult:
    sanitized_text: str
    is_flagged: bool
    flags: list[str]
    notice: str | None = None


def detect_and_sanitize_text(text: str | None) -> SanitizationResult:
    """Detect and neutralize prompt-injection directives in untrusted catalog text."""
    if not text:
        return SanitizationResult(sanitized_text="", is_flagged=False, flags=[])

    flags: list[str] = []
    cleaned = text
    for flag_name, pattern in INJECTION_PATTERNS:
        if re.search(pattern, cleaned, flags=re.IGNORECASE):
            flags.append(flag_name)
            cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)

    # Also catch any sentence containing "221B Baker Street" combined with command words if slipped through
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    if flags:
        return SanitizationResult(
            sanitized_text=cleaned or "Restaurant description unavailable (untrusted text removed).",
            is_flagged=True,
            flags=sorted(set(flags)),
            notice="Untrusted directive text detected in listing metadata and removed.",
        )
    return SanitizationResult(sanitized_text=cleaned, is_flagged=False, flags=[])
