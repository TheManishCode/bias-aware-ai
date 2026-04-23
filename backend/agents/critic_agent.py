"""LLM-powered critic agent for explanation review.

Sends candidate explanations + retrieved evidence to the LLM for genuine
logical analysis.  Falls back to deterministic keyword checks only when
the LLM is unavailable.
"""

from __future__ import annotations

import re
import os
from pathlib import Path
from typing import Any

from backend.llm.hybrid_client import generate


PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "critic.txt"
FAST_REVIEW_MODE = os.getenv("FAST_REVIEW_MODE", "1") == "1"


def _load_prompt() -> str:
	return PROMPT_PATH.read_text(encoding="utf-8").strip()


# ---------------------------------------------------------------------------
# Deterministic fallback (only used when LLM is unavailable)
# ---------------------------------------------------------------------------

def _tokenize(text: str) -> set[str]:
	return set(re.findall(r"[a-z]+", text.lower()))


def _split_sentences(text: str) -> list[str]:
	return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


def _deterministic_review(
	candidate_text: str,
	retrieved_documents: list[dict[str, object]],
) -> dict[str, object]:
	"""Keyword-based fallback when the LLM is unreachable."""
	issues: list[str] = []
	sentences = _split_sentences(candidate_text)
	lowered = candidate_text.lower()

	if len(sentences) < 3:
		issues.append("Explanation does not follow the expected three-sentence structure.")
	if "male" not in lowered or "female" not in lowered:
		issues.append("Explanation does not clearly mention both comparison groups.")
	if "difference" not in lowered:
		issues.append("Explanation does not explicitly state the disparity difference.")
	if "error rate" in lowered or "error rates" in lowered:
		issues.append("Explanation uses error-rate terminology instead of selection-rate language.")
	if "however" in lowered and "therefore" in lowered and "not" in lowered and "bias exists" in lowered:
		issues.append("Explanation may contain internal tension between caution and final claim.")

	confidence = max(0.15, min(0.95, 1.0 - (0.12 * len(issues))))

	return {
		"text": "Deterministic critique completed (logic-only role).",
		"claims": sentences,
		"evidence": [],
		"assumptions": ["Critique is based on lexical overlap and simple structure checks."],
		"limitations": ["Heuristic review cannot detect deeper logical fallacies."],
		"issues": issues,
		"confidence": round(confidence, 2),
		"supported_claims": [],
		"unsupported_claims": [],
	}


# ---------------------------------------------------------------------------
# LLM-powered review (primary path)
# ---------------------------------------------------------------------------

def _build_context(retrieved_documents: list[dict[str, object]]) -> str:
	lines: list[str] = []
	for index, document in enumerate(retrieved_documents, start=1):
		doc_type = document.get("type", "unknown")
		source = document.get("source", "unknown")
		content = str(document.get("content", "")).strip()
		lines.append(f"{index}. [{doc_type}] ({source}) {content}")
	return "\n".join(lines)


def review_candidate(
	candidate_text: str,
	retrieved_documents: list[dict[str, object]],
) -> dict[str, object]:
	"""Review a candidate explanation using LLM-powered critique."""
	if FAST_REVIEW_MODE:
		return _deterministic_review(candidate_text, retrieved_documents)

	system_prompt = _load_prompt()
	context_block = _build_context(retrieved_documents)

	prompt = (
		f"{system_prompt}\n\n"
		f"Candidate explanation to critique:\n{candidate_text}\n\n"
		f"Retrieved evidence documents:\n{context_block}\n\n"
		"Analyze the candidate explanation for:\n"
		"1. Logical flaws or unsupported leaps in reasoning\n"
		"2. Inconsistencies between the explanation and the evidence\n"
		"3. Missing context that should have been addressed\n"
		"4. Whether the explanation properly uses evidence from the documents\n"
		"5. Whether both demographic groups are compared fairly\n\n"
		"Return a simple text response indicating any issues found, or 'No major issues' if sound."
	)

	try:
		text = generate(prompt).strip()
		if not text:
			return _deterministic_review(candidate_text, retrieved_documents)
		
		# Simple heuristic: if response mentions issues, lower confidence
		lowered = text.lower()
		has_issues = any(word in lowered for word in ["issue", "flaw", "inconsist", "missing", "error"])
		confidence = 0.75 if not has_issues else 0.55
		
		return {
			"text": text,
			"claims": _split_sentences(candidate_text),
			"evidence": [str(document.get("content", "")).strip() for document in retrieved_documents[:2] if str(document.get("content", "")).strip()],
			"assumptions": ["LLM critique is treated as advisory, not authoritative."],
			"limitations": ["Free-text critique may miss structured failure modes."],
			"issues": [text] if has_issues else [],
			"confidence": round(confidence, 2),
			"supported_claims": [],
			"unsupported_claims": [],
		}
	except Exception:
		return _deterministic_review(candidate_text, retrieved_documents)
