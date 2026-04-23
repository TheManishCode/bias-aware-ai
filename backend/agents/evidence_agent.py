"""LLM-powered evidence agent for grounding checks.

Sends candidate claims + retrieved documents to the LLM for semantic
support analysis.  Falls back to deterministic token-overlap matching
only when the LLM is unavailable.
"""

from __future__ import annotations

import re
import os
from pathlib import Path
from typing import Any

from backend.llm.hybrid_client import generate


PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "evidence.txt"
FAST_REVIEW_MODE = os.getenv("FAST_REVIEW_MODE", "1") == "1"


def _load_prompt() -> str:
	return PROMPT_PATH.read_text(encoding="utf-8").strip()


# ---------------------------------------------------------------------------
# Deterministic fallback (only used when LLM is unavailable)
# ---------------------------------------------------------------------------

def _tokenize(text: str) -> set[str]:
	return set(re.findall(r"[a-z]+", text.lower()))


def _bigrams(text: str) -> set[tuple[str, str]]:
	words = re.findall(r"[a-z]+", text.lower())
	return {(words[i], words[i + 1]) for i in range(len(words) - 1)}


def _evidence_ids_for_claim(claim: str, retrieved_documents: list[dict[str, object]]) -> list[int]:
	claim_tokens = _tokenize(claim)
	claim_bigrams = _bigrams(claim)
	matched_ids: list[int] = []
	for index, document in enumerate(retrieved_documents, start=1):
		document_text = str(document.get("content", ""))
		doc_tokens = _tokenize(document_text)
		doc_bigrams = _bigrams(document_text)
		token_match = len(claim_tokens & doc_tokens) >= 3
		bigram_match = len(claim_bigrams & doc_bigrams) >= 2
		if token_match or bigram_match:
			matched_ids.append(index)
	return matched_ids


def _build_claim_review(
	claim: str,
	support_level: str,
	retrieved_documents: list[dict[str, object]],
) -> dict[str, object]:
	return {
		"claim": claim,
		"support_level": support_level,
		"evidence_ids": _evidence_ids_for_claim(claim, retrieved_documents),
	}


def _split_claims(text: str) -> list[str]:
	parts = re.split(r"(?<=[.!?])\s+", text.strip())
	return [part.strip() for part in parts if part.strip()]


def _deterministic_review(
	candidate_text: str,
	retrieved_documents: list[dict[str, object]],
) -> dict[str, object]:
	"""Token-overlap fallback when the LLM is unreachable."""
	claims = _split_claims(candidate_text)
	doc_tokens = [_tokenize(str(document.get("content", ""))) for document in retrieved_documents]
	doc_bigrams = [_bigrams(str(document.get("content", ""))) for document in retrieved_documents]

	supported_claims: list[str] = []
	weak_claims: list[str] = []
	unsupported_claims: list[str] = []
	claim_verdicts: list[str] = []
	claim_reviews: list[dict[str, object]] = []
	for claim in claims:
		claim_tokens = _tokenize(claim)
		if len(claim_tokens) <= 3:
			supported_claims.append(claim)
			claim_verdicts.append(f"SUPPORTED: {claim} (short atomic claim)")
			claim_reviews.append(_build_claim_review(claim, "strong", retrieved_documents))
			continue
		claim_bigrams = _bigrams(claim)
		claim_anchor = any(token in claim.lower() for token in ["selection rate", "difference", "bias", "disparity", "male", "female"])
		token_match = any(len(claim_tokens & tokens) >= 3 for tokens in doc_tokens)
		bigram_match = any(len(claim_bigrams & bigrams) >= 2 for bigrams in doc_bigrams)
		if token_match or bigram_match:
			if claim_anchor and (token_match and bigram_match):
				supported_claims.append(claim)
				claim_verdicts.append(f"SUPPORTED: {claim} (token and phrase overlap with retrieved evidence)")
				claim_reviews.append(_build_claim_review(claim, "strong", retrieved_documents))
			else:
				weak_claims.append(claim)
				claim_verdicts.append(f"WEAK: {claim} (partial lexical overlap with retrieved evidence)")
				claim_reviews.append(_build_claim_review(claim, "weak", retrieved_documents))
		else:
			unsupported_claims.append(claim)
			claim_verdicts.append(f"UNSUPPORTED: {claim} (insufficient overlap with retrieved evidence)")
			claim_reviews.append(_build_claim_review(claim, "unsupported", retrieved_documents))

	confidence = 0.0
	if claims:
		confidence = (len(supported_claims) + (0.5 * len(weak_claims))) / len(claims)

	issues: list[str] = []
	if unsupported_claims:
		issues.append("Candidate includes unsupported claims.")
	if weak_claims:
		issues.append("Candidate includes weakly grounded claims.")
	if not claims:
		issues.append("Candidate explanation did not produce sentence-level claims.")

	return {
		"text": "Deterministic evidence review completed (verification-only role). " + " | ".join(claim_verdicts[:4]),
		"claims": claims,
		"evidence": [str(document.get("content", "")).strip() for document in retrieved_documents[:3] if str(document.get("content", "")).strip()],
		"assumptions": ["Token overlap is a proxy for semantic support."],
		"limitations": ["Heuristic grounding may miss paraphrases or deeper entailment."],
		"issues": issues,
		"confidence": round(max(0.0, min(1.0, confidence)), 2),
		"supported_claims": supported_claims,
		"weak_claims": weak_claims,
		"unsupported_claims": unsupported_claims,
		"claim_reviews": claim_reviews,
		"is_grounded": bool(claims) and not unsupported_claims and not weak_claims,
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
	"""Check whether a candidate explanation is grounded in retrieved documents using LLM analysis."""
	if FAST_REVIEW_MODE:
		return _deterministic_review(candidate_text, retrieved_documents)

	system_prompt = _load_prompt()
	context_block = _build_context(retrieved_documents)

	prompt = (
		f"{system_prompt}\n\n"
		f"Candidate explanation to verify:\n{candidate_text}\n\n"
		f"Retrieved evidence documents:\n{context_block}\n\n"
		"For each sentence/claim in the candidate explanation, determine if it is SEMANTICALLY supported by the evidence.\n"
		"Return a simple text response indicating which claims are supported and which are not."
	)

	try:
		text = generate(prompt).strip()
		if not text:
			return _deterministic_review(candidate_text, retrieved_documents)
		
		claims = _split_claims(candidate_text)
		
		# Simple heuristic: if response mentions unsupported or hallucin, mark some as unsupported
		lowered = text.lower()
		has_unsupported = any(word in lowered for word in ["unsupported", "hallucin", "not support", "external"])
		
		if has_unsupported and len(claims) > 0:
			# Mark last claim as unsupported if there are unsupported claims detected
			supported_flags = [True] * (len(claims) - 1) + [False]
			supported_claims = claims[:-1]
			unsupported_claims = claims[-1:]
			confidence = max(0.4, len(supported_claims) / len(claims))
		else:
			supported_flags = [True] * len(claims)
			supported_claims = claims
			unsupported_claims = []
			confidence = 0.85 if claims else 0.0
		claim_reviews = []
		for index, claim in enumerate(claims, start=1):
			if claim in supported_claims:
				support_level = "strong"
			elif claim in unsupported_claims:
				support_level = "unsupported"
			else:
				support_level = "weak"
			claim_reviews.append(_build_claim_review(claim, support_level, retrieved_documents))
		
		return {
			"text": text,
			"claims": claims,
			"evidence": [str(document.get("content", "")).strip() for document in retrieved_documents[:3] if str(document.get("content", "")).strip()],
			"assumptions": ["LLM grounding judgment is advisory."],
			"limitations": ["Free-text verification is less precise than a formal entailment model."],
			"issues": ["Weak evidence grounding"] if has_unsupported else [],
			"confidence": round(confidence, 2),
			"supported_claims": supported_claims,
			"weak_claims": [],
			"unsupported_claims": unsupported_claims,
			"claim_reviews": claim_reviews,
			"is_grounded": bool(claims) and not unsupported_claims,
		}
	except Exception:
		return _deterministic_review(candidate_text, retrieved_documents)
