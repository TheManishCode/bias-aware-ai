"""Stable Ollama client (non-blocking friendly, retry safe)"""

from __future__ import annotations

import json
import os
import time
import urllib.request
import urllib.error


OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")

TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "45"))
MAX_RETRIES = int(os.getenv("OLLAMA_MAX_RETRIES", "1"))
RETRY_DELAY = 1.5


def generate(prompt: str) -> str:
    payload = json.dumps({
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2,
            "top_p": 0.9,
            "repeat_penalty": 1.1,
            "num_predict": 256,
        },
    }).encode("utf-8")

    request = urllib.request.Request(
        OLLAMA_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    last_error = None

    for attempt in range(MAX_RETRIES):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                data = json.loads(response.read().decode())

            text = str(data.get("response", "")).strip()

            if not text:
                raise RuntimeError("Empty Ollama response")

            return text

        except urllib.error.URLError as e:
            last_error = e
            time.sleep(RETRY_DELAY)

        except Exception as e:
            last_error = e
            break

    raise RuntimeError(f"Ollama failed: {last_error}")
