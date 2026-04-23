"""LLM-powered hallucination guard service.

Sends claims + retrieved documents to the LLM for semantic verification.
Falls back to deterministic token-overlap matching only when the LLM is
unavailable.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from backend.llm.hybrid_client import generate


PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "halluguard.txt"


def _load_prompt() -> str:
	try:
		return PROMPT_PATH.read_text(encoding="utf-8").strip()
	except FileNotFoundError:
		return "You are a hallucination verification agent."


# ---------------------------------------------------------------------------
# Deterministic fallback (only used when LLM is unavailable)
# ---------------------------------------------------------------------------

def _tokenize(text: str) -> set[str]:
	return set(re.findall(r"[a-z]+", text.lower()))


def _split_claims(text: str) -> list[str]:
	parts = re.split(r"(?<=[.!?])\s+", text.strip())
	return [part.strip() for part in parts if part.strip()]


def _deterministic_verify(
	explanation: str,
	retrieved_documents: list[dict[str, Any]],
	confidence_threshold: float,
) -> dict[str, Any]:
	"""Token-overlap fallback when the LLM is unreachable."""
	claims = _split_claims(explanation)
	doc_token_sets = [_tokenize(str(document.get("content", ""))) for document in retrieved_documents]

	supported: list[bool] = []
	for claim in claims:
		claim_tokens = _tokenize(claim)
		is_supported = any(len(claim_tokens & doc_tokens) >= 3 for doc_tokens in doc_token_sets)
		supported.append(is_supported)

	if claims:
		confidence = sum(1 for value in supported if value) / len(claims)
	else:
		confidence = 0.0

	warning = None
	if confidence < confidence_threshold:
		warning = "Explanation may be unreliable (deterministic check, LLM unavailable)"

	return {
		"claims": claims,
		"supported": supported,
		"confidence": round(confidence, 2),
		"warning": warning,
	}


# ---------------------------------------------------------------------------
# Claim extraction (shared)
# ---------------------------------------------------------------------------

def extract_claims(text: str) -> list[str]:
	"""Split explanation text into simple sentence-level claims."""
	parts = re.split(r"(?<=[.!?])\s+", text.strip())
	claims = [part.strip() for part in parts if part.strip()]
	return claims


# ---------------------------------------------------------------------------
# LLM-powered verification (primary path)
# ---------------------------------------------------------------------------

def _build_context(retrieved_documents: list[dict[str, Any]]) -> str:
	lines: list[str] = []
	for index, document in enumerate(retrieved_documents, start=1):
		doc_type = document.get("type", "unknown")
		source = document.get("source", "unknown")
		content = str(document.get("content", "")).strip()
		lines.append(f"{index}. [{doc_type}] ({source}) {content}")
	return "\n".join(lines)


def verify_claims(
	explanation: str,
	retrieved_documents: list[dict[str, Any]],
	confidence_threshold: float = 0.75,
) -> dict[str, Any]:
	"""Verify claims in an explanation against evidence using LLM analysis.

	Output schema:
	{
	  "claims": [...],
	  "supported": [true, false, ...],
	  "confidence": 0.0-1.0,
	  "warning": str | None
	}
	"""
	system_prompt = _load_prompt()
	context_block = _build_context(retrieved_documents)
	claims = extract_claims(explanation)

	prompt = (
		f"{system_prompt}\n\n"
		f"Explanation to verify:\n{explanation}\n\n"
		f"Evidence documents:\n{context_block}\n\n"
		"For each claim/sentence in the explanation, determine if it is supported by the evidence.\n"
		"Return a simple text response indicating which claims are supported and which are not."
	)

	try:
		text = generate(prompt).strip()
		if not text:
			return _deterministic_verify(explanation, retrieved_documents, confidence_threshold)
		
		# Simple heuristic: mark all claims as supported if response is positive
		lowered = text.lower()
		has_hallucination = any(word in lowered for word in ["unsupported", "hallucin", "external", "not support"])
		
		if has_hallucination:
			supported_flags = [False] * len(claims)
			confidence = 0.4
		else:
			supported_flags = [True] * len(claims)
			confidence = 0.85
		
		warning = text if has_hallucination else None
		
		return {
			"claims": claims,
			"supported": supported_flags,
			"confidence": round(confidence, 2),
			"warning": warning,
		}
	except Exception:
		return _deterministic_verify(explanation, retrieved_documents, confidence_threshold)
