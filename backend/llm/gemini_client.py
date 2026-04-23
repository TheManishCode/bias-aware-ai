"""Robust Gemini client"""

from __future__ import annotations

import json
import os
import time
import urllib.request
import urllib.error

from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

TIMEOUT = 20
MAX_RETRIES = 3
RETRY_DELAY = 2

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


def generate(prompt: str) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("Missing GEMINI_API_KEY")

    url = f"{BASE_URL}/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"

    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 512,
        },
    }).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    last_error = None

    for attempt in range(MAX_RETRIES):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                data = json.loads(response.read().decode())

            candidates = data.get("candidates", [])
            if not candidates:
                raise RuntimeError(f"No candidates: {data}")

            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts:
                raise RuntimeError(f"No parts: {data}")

            text = parts[0].get("text", "").strip()

            if not text:
                raise RuntimeError("Empty Gemini response")

            return text

        except urllib.error.HTTPError as e:
            body = e.read().decode() if hasattr(e, "read") else str(e)

            if e.code == 400:
                raise RuntimeError(f"Invalid API key or request: {body}")

            if e.code == 503:
                time.sleep(RETRY_DELAY)
                last_error = e
                continue

            raise RuntimeError(f"HTTP {e.code}: {body}")

        except urllib.error.URLError as e:
            time.sleep(RETRY_DELAY)
            last_error = e
            continue

    raise RuntimeError(f"Gemini failed after retries: {last_error}")