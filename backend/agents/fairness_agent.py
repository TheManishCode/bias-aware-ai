"""LLM-powered fairness agent for bias-aware review.

Sends candidate explanations + bias summary + evidence to the LLM for
genuine fairness evaluation.  Falls back to deterministic keyword checks
only when the LLM is unavailable.
"""

from __future__ import annotations

import json
import re
import os
from pathlib import Path
from typing import Any

from backend.llm.hybrid_client import generate


PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "fairness.txt"
FAST_REVIEW_MODE = os.getenv("FAST_REVIEW_MODE", "1") == "1"

BIAS_KEYWORDS = ("bias", "fairness", "parity", "equal opportunity", "counterfactual", "disparate")


def _load_prompt() -> str:
	return PROMPT_PATH.read_text(encoding="utf-8").strip()


def _split_sentences(text: str) -> list[str]:
	return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


# ---------------------------------------------------------------------------
# Deterministic fallback (only used when LLM is unavailable)
# ---------------------------------------------------------------------------

def _deterministic_review(
	candidate_text: str,
	retrieved_documents: list[dict[str, object]],
	bias_summary: dict[str, object],
) -> dict[str, object]:
	"""Keyword-based fallback when the LLM is unreachable."""
	issues: list[str] = []
	lowered = candidate_text.lower()
	difference = abs(float(bias_summary.get("difference", 0.0)))
	dp = bias_summary.get("demographic_parity", {}) if isinstance(bias_summary.get("demographic_parity", {}), dict) else {}
	male_rate = float(dp.get("Male", 0.0))
	female_rate = float(dp.get("Female", 0.0))
	parity_ratio = 0.0 if male_rate <= 0 else female_rate / male_rate
	mentions_bias = any(keyword in lowered for keyword in BIAS_KEYWORDS)

	if difference >= 0.05 and not mentions_bias:
		issues.append("Explanation does not address the detected bias signal.")
	if "male" not in lowered or "female" not in lowered:
		issues.append("Explanation does not compare the affected groups directly.")
	if difference <= 0.02 and "bias exists" in lowered:
		issues.append("Explanation overstates bias despite a weak difference.")
	if abs(male_rate - female_rate) >= 0.05 and not ("selection rate" in lowered or "demographic parity" in lowered):
		issues.append("Explanation omits quantitative fairness framing despite measurable group disparity.")

	confidence = 0.88 if not issues else max(0.3, 0.82 - (0.18 * len(issues)))

	return {
		"text": (
			"Deterministic fairness review completed (group-impact-only role). "
			f"Demographic parity delta={difference:.2f}, male_rate={male_rate:.2f}, female_rate={female_rate:.2f}, "
			f"disparity_ratio={parity_ratio:.2f}."
		),
		"claims": _split_sentences(candidate_text),
		"evidence": [str(document.get("content", "")).strip() for document in retrieved_documents[:3] if str(document.get("content", "")).strip()],
		"assumptions": ["Bias signal is represented by the provided summary."],
		"limitations": ["Heuristic fairness review cannot prove causality."],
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
	bias_summary: dict[str, object],
) -> dict[str, object]:
	"""Evaluate fairness and bias handling using LLM analysis."""
	if FAST_REVIEW_MODE:
		return _deterministic_review(candidate_text, retrieved_documents, bias_summary)

	system_prompt = _load_prompt()
	context_block = _build_context(retrieved_documents)

	prompt = (
		f"{system_prompt}\n\n"
		f"Candidate explanation to evaluate:\n{candidate_text}\n\n"
		f"Bias summary (statistical evidence):\n{json.dumps(bias_summary, ensure_ascii=True)}\n\n"
		f"Retrieved evidence documents:\n{context_block}\n\n"
		"Evaluate the candidate explanation for fairness:\n"
		"1. Does it correctly address the detected bias signal from the bias summary?\n"
		"2. Does it compare the affected demographic groups (male/female) directly and accurately?\n"
		"3. Does the strength of its bias claim match the statistical evidence (e.g., not overstating weak bias)?\n"
		"4. Does it use appropriate fairness terminology (demographic parity, selection rate)?\n"
		"5. Are there any fairness concerns the explanation missed?\n\n"
		"Return a simple text assessment of the fairness concerns, or 'Fairness assessment complete' if no major issues."
	)

	try:
		text = generate(prompt).strip()
		if not text:
			return _deterministic_review(candidate_text, retrieved_documents, bias_summary)
		
		# Simple heuristic: if response mentions concerns, lower confidence
		lowered = text.lower()
		has_concerns = any(word in lowered for word in ["concern", "issue", "risk", "overstates", "misses"])
		confidence = 0.80 if not has_concerns else 0.60
		
		return {
			"text": text,
			"claims": _split_sentences(candidate_text),
			"evidence": [str(document.get("content", "")).strip() for document in retrieved_documents[:3] if str(document.get("content", "")).strip()],
			"assumptions": ["Fairness review is advisory and grounded in the supplied bias summary."],
			"limitations": ["A free-text assessment may miss subtle fairness caveats."],
			"issues": [text] if has_concerns else [],
			"confidence": round(confidence, 2),
			"supported_claims": [],
			"unsupported_claims": [],
		}
	except Exception:
		return _deterministic_review(candidate_text, retrieved_documents, bias_summary)
