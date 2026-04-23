"""Hybrid LLM client (Gemini + Ollama race)"""

from __future__ import annotations

import time
import os
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FuturesTimeout

from backend.llm import gemini_client, ollama_client


TIMEOUT = float(os.getenv("HYBRID_LLM_TIMEOUT", "60.0"))
DIAG = os.getenv("HYBRID_LLM_DIAG", "1") == "1"
DISABLE_GEMINI = os.getenv("DISABLE_GEMINI", "0") == "1"
GEMINI_QUOTA_COOLDOWN_SECONDS = int(os.getenv("GEMINI_QUOTA_COOLDOWN_SECONDS", "300"))

last_provider = "none"
last_latency = 0.0
_gemini_disabled_until = 0.0


def get_last_provider():
    return last_provider


def get_last_latency():
    return last_latency


def _call(fn, prompt, name):
    start = time.time()
    try:
        result = fn(prompt)
        return name, result, time.time() - start, None
    except Exception as e:
        return name, None, time.time() - start, str(e)


def generate(prompt: str) -> str:
    global last_provider, last_latency
    global _gemini_disabled_until

    errors: dict[str, str] = {}
    started_at = time.time()
    now = time.time()
    use_gemini = (not DISABLE_GEMINI) and (now >= _gemini_disabled_until)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {
            pool.submit(_call, ollama_client.generate, prompt, "ollama"): "ollama",
        }
        if use_gemini:
            futures[pool.submit(_call, gemini_client.generate, prompt, "gemini")] = "gemini"

        try:
            for future in as_completed(futures, timeout=TIMEOUT):
                name, result, latency, err = future.result()
                if result:
                    last_provider = name
                    last_latency = latency
                    return result.strip()
                errors[name] = str(err or "provider returned empty result")
                if name == "gemini" and any(
                    marker in errors[name].lower()
                    for marker in ("429", "quota", "resource_exhausted")
                ):
                    _gemini_disabled_until = time.time() + GEMINI_QUOTA_COOLDOWN_SECONDS
        except FuturesTimeout:
            pass

        elapsed = time.time() - started_at
        for future, provider_name in futures.items():
            if future.done():
                if provider_name in errors:
                    continue
                try:
                    name, result, latency, err = future.result()
                    if result:
                        last_provider = name
                        last_latency = latency
                        return result.strip()
                    errors[name] = str(err or "provider returned empty result")
                    if name == "gemini" and any(
                        marker in errors[name].lower()
                        for marker in ("429", "quota", "resource_exhausted")
                    ):
                        _gemini_disabled_until = time.time() + GEMINI_QUOTA_COOLDOWN_SECONDS
                except Exception as e:
                    errors[provider_name] = str(e)
            else:
                future.cancel()
                errors[provider_name] = f"timed out after {elapsed:.1f}s (limit {TIMEOUT:.1f}s)"

    if DIAG:
        print("[LLM][hybrid] provider failures:", errors)
    raise RuntimeError(
        "All LLM providers failed: "
        + "; ".join(f"{provider}={reason}" for provider, reason in errors.items())
    )