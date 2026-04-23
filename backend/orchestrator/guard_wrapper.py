"""Wrapper around the existing HalluGuard service."""

from __future__ import annotations

import re
from typing import Any

from backend.services.halluguard import verify_claims


def _tokenize(text: str) -> set[str]:
	return set(re.findall(r"[a-z0-9]+", text.lower()))


def _grounding_score(explanation: str, retrieved_documents: list[dict[str, Any]]) -> float:
	claims = [part.strip() for part in re.split(r"(?<=[.!?])\s+", explanation.strip()) if part.strip()]
	if not claims:
		return 0.0
	doc_tokens = [_tokenize(str(document.get("content", ""))) for document in retrieved_documents]
	if not doc_tokens:
		return 0.0
	weighted = 0.0
	for claim in claims:
		claim_tokens = _tokenize(claim)
		if not claim_tokens:
			continue
		token_overlap = max((len(claim_tokens & tokens) / max(1, len(claim_tokens))) for tokens in doc_tokens)
		weighted += token_overlap
	return max(0.0, min(1.0, weighted / len(claims)))


def verify(
	explanation: str,
	retrieved_documents: list[dict[str, Any]],
	confidence_threshold: float = 0.75,
) -> dict[str, Any]:
	"""Verify a selected explanation with the black-box HalluGuard module."""
	result = verify_claims(
		explanation=explanation,
		retrieved_documents=retrieved_documents,
		confidence_threshold=confidence_threshold,
	)
	confidence = float(result.get("confidence", 0.0))
	grounding = _grounding_score(explanation, retrieved_documents)
	confidence = min(1.0, max(confidence, 0.45 * confidence + 0.55 * grounding))
	warning = result.get("warning")
	if grounding >= 0.7 and confidence < 0.7:
		warning = (warning + " " if warning else "") + "Evidence coverage is strong but HalluGuard was conservative."
	return {
		"claims": list(result.get("claims", [])),
		"supported": list(result.get("supported", [])),
		"confidence": round(confidence, 2),
		"warning": warning,
		"is_acceptable": confidence >= confidence_threshold,
		"should_reject": confidence < 0.5,
	}
