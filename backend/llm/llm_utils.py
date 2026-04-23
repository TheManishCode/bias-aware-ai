"""Robust LLM utilities with safe JSON handling + trace support"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Callable

from backend.llm import hybrid_client


# ---------- JSON EXTRACTION ----------

_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def extract_json(text: str) -> dict[str, Any] | None:
    """Try to extract JSON from messy LLM output."""
    if not text:
        return None

    # direct parse
    try:
        return json.loads(text)
    except:
        pass

    # extract {...}
    match = _JSON_RE.search(text)
    if match:
        try:
            return json.loads(match.group())
        except:
            pass

    return None


# ---------- TRACE ----------

_trace: list[dict[str, Any]] = []


def reset_llm_trace():
    global _trace
    _trace = []


def get_llm_trace():
    return _trace


def _record(context, mode, status, provider, reason, latency, raw=""):
    _trace.append({
        "context": context,
        "mode": mode,
        "status": status,
        "provider": provider,
        "reason": reason,
        "latency_ms": round(latency, 1),
        "preview": raw[:150] if raw else ""
    })


# ---------- JSON CALL ----------

def llm_json_call(
    prompt: str,
    fallback: Callable[[], dict[str, Any]],
    context_label: str = "json_call",
    required_keys: tuple[str, ...] | None = None,
) -> dict[str, Any]:

    start = time.time()

    try:
        raw = hybrid_client.generate(prompt)
        latency = (time.time() - start) * 1000
        provider = hybrid_client.get_last_provider()

        parsed = extract_json(raw)

        # ✅ CASE 1: VALID JSON
        if parsed:
            _record(context_label, "json", "success", provider, "parsed_json", latency, raw)
            return parsed

        # ✅ CASE 2: JSON FAIL → USE TEXT
        _record(context_label, "json", "partial", provider, "json_failed_using_text", latency, raw)

        return {
            "text": raw.strip(),
            "confidence": 0.6,
            "issues": ["json_parse_failed"]
        }

    except Exception as e:
        latency = (time.time() - start) * 1000

        _record(context_label, "json", "fallback", "none", str(e), latency)

        return fallback()


# ---------- TEXT CALL ----------

def llm_text_call(
    prompt: str,
    fallback: Callable[[], str],
    context_label: str = "text_call",
) -> str:

    start = time.time()

    try:
        text = hybrid_client.generate(prompt).strip()
        latency = (time.time() - start) * 1000
        provider = hybrid_client.get_last_provider()

        if text:
            _record(context_label, "text", "success", provider, "ok", latency, text)
            return text

        _record(context_label, "text", "fallback", provider, "empty_text", latency)
        return fallback()

    except Exception as e:
        latency = (time.time() - start) * 1000
        _record(context_label, "text", "fallback", "none", str(e), latency)
        return fallback()