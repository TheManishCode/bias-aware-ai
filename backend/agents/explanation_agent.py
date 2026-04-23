"""Explanation agent for grounded candidate generation."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from backend.llm.hybrid_client import generate
from backend.llm.llm_utils import extract_json


PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "explanation.txt"


def _load_prompt() -> str:
	return PROMPT_PATH.read_text(encoding="utf-8").strip()


def _build_context(retrieved_documents: list[dict[str, Any]]) -> str:
	lines: list[str] = []
	for index, document in enumerate(retrieved_documents, start=1):
		doc_type = document.get("type", "unknown")
		source = document.get("source", "unknown")
		content = str(document.get("content", "")).strip()
		lines.append(f"{index}. [{doc_type}] ({source}) {content}")
	return "\n".join(lines)


def _split_sentences(text: str) -> list[str]:
	return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


def _remove_intro_lines(text: str) -> str:
	cleaned = re.sub(r"(?im)^\s*(here are|here is|explanations?:|output:).*$", "", text)
	cleaned = re.sub(r"```(?:json|text)?", "", cleaned, flags=re.IGNORECASE)
	cleaned = cleaned.replace("```", "")
	return cleaned.strip()


def _extract_primary_explanation(raw_text: str) -> str:
	cleaned = _remove_intro_lines(raw_text)
	parsed = extract_json(cleaned) or extract_json(raw_text)
	if isinstance(parsed, dict):
		explanations = parsed.get("explanations")
		if isinstance(explanations, list):
			for explanation in explanations:
				text = _remove_intro_lines(str(explanation)).strip()
				if text:
					return text
		fallback_text = _remove_intro_lines(str(parsed.get("text", ""))).strip()
		if fallback_text:
			return fallback_text
	match = re.search(r'"explanations"\s*:\s*\[(.*?)\]', cleaned, re.IGNORECASE | re.DOTALL)
	if match:
		chunk = match.group(1)
		string_match = re.search(r'"((?:\\.|[^"\\])*)"', chunk, re.DOTALL)
		if string_match:
			try:
				return bytes(string_match.group(1), "utf-8").decode("unicode_escape").strip()
			except Exception:
				return string_match.group(1).strip()
	return cleaned


def _extract_evidence(retrieved_documents: list[dict[str, Any]], limit: int = 2) -> list[str]:
	evidence: list[str] = []
	for document in retrieved_documents[:limit]:
		content = str(document.get("content", "")).strip()
		if content:
			evidence.append(content)
	return evidence


def _candidate(
	text: str,
	*,
	claims: list[str] | None = None,
	evidence: list[str] | None = None,
	assumptions: list[str] | None = None,
	limitations: list[str] | None = None,
	confidence: float = 0.9,
	source: str = "llm",
) -> dict[str, Any]:
	return {
		"text": text.strip(),
		"claims": claims if claims is not None else _split_sentences(text),
		"evidence": evidence if evidence is not None else [],
		"assumptions": assumptions if assumptions is not None else [],
		"limitations": limitations if limitations is not None else [],
		"issues": [],
		"confidence": confidence,
		"supported_claims": [],
		"unsupported_claims": [],
		"source": source,
	}


def _validate_candidate(candidate: dict[str, Any]) -> bool:
	required = ["text", "claims", "evidence", "confidence"]
	if not isinstance(candidate, dict):
		return False
	if not all(key in candidate for key in required):
		return False
	if not isinstance(candidate.get("claims"), list):
		return False
	if not isinstance(candidate.get("evidence"), list):
		return False
	try:
		float(candidate.get("confidence", 0.0))
	except (TypeError, ValueError):
		return False
	return bool(str(candidate.get("text", "")).strip())


def _normalize_candidate(raw_text: str, retrieved_documents: list[dict[str, Any]]) -> dict[str, Any]:
	text = _remove_intro_lines(raw_text)
	if not text:
		text = "INSUFFICIENT_CONTEXT"
	return _candidate(
		text,
		claims=_split_sentences(text),
		evidence=_extract_evidence(retrieved_documents, limit=2),
		assumptions=["Normalized from unstructured provider output."],
		limitations=["Provider response did not fully match structured schema and required normalization."],
		confidence=0.55,
		source="normalized_fallback",
	)


def run_explanation(query: str) -> dict[str, Any]:
	"""Generate plain-text explanation without strict JSON parsing."""
	text = generate(query)
	return {
		"explanation": text,
		"confidence": 0.9,
	}


def _structured_base_candidates(
	decision_input: str,
	bias_context: dict[str, Any],
	retrieved_documents: list[dict[str, Any]],
	prompt_text: str,
) -> list[dict[str, Any]]:
	metric_type = str(bias_context.get("metric_type", "demographic_parity"))
	raw = ""
	base_text = ""
	for _ in range(2):
		try:
			raw = generate(
				prompt_text
				+ "\n\nReturn ONLY valid JSON with key 'explanations'. No commentary before or after JSON."
			)
		except Exception as exc:
			raw = f"INSUFFICIENT_CONTEXT: {exc}"
		base_text = _extract_primary_explanation(raw)
		if base_text:
			break

	if not base_text:
		base_text = _extract_primary_explanation(raw) or "INSUFFICIENT_CONTEXT"

	male_rate = float(bias_context.get("male_rate", 0.0))
	female_rate = float(bias_context.get("female_rate", 0.0))
	difference = float(bias_context.get("difference", 0.0))
	evidence = _extract_evidence(retrieved_documents, limit=3)
	key_evidence = evidence[:2]
	claims = _split_sentences(base_text)[:3]

	base_candidate = _candidate(
		base_text,
		claims=claims,
		evidence=key_evidence,
		assumptions=[f"Metric type is {metric_type}", f"Decision input is: {decision_input}"],
		limitations=["Generated from a single provider pass and may need synthesis with other candidates."],
		confidence=0.82,
		source="llm_base",
	)

	analytic_text = (
		f"Male selection rate is {male_rate:.2f}, female selection rate is {female_rate:.2f}, and the difference is {difference:.2f}. "
		f"This indicates that bias exists in these selection rates. According to the retrieved documents, the disparity should be interpreted alongside the evidence that {key_evidence[0] if key_evidence else 'the retrieved evidence'} and {key_evidence[1] if len(key_evidence) > 1 else 'the bias summary'}."
	)
	analytic_candidate = _candidate(
		analytic_text,
		claims=_split_sentences(analytic_text),
		evidence=key_evidence,
		assumptions=["The statistical disparity is meaningful enough to justify bias discussion."],
		limitations=["Deterministic synthesis prioritizes clarity over rhetorical variety."],
		confidence=0.78,
		source="analytic",
	)

	cautious_text = (
		f"Male selection rate is {male_rate:.2f}, female selection rate is {female_rate:.2f}, and the difference is {difference:.2f}. "
		"The evidence suggests a disparity, but the explanation should stay cautious about causal claims unless the retrieved context directly supports them. "
		f"One supporting source notes that {key_evidence[0] if key_evidence else 'the disparity should be checked against the retrieved context'}."
	)
	cautious_candidate = _candidate(
		cautious_text,
		claims=_split_sentences(cautious_text),
		evidence=key_evidence,
		assumptions=["A cautious framing is safer when the evidence is mostly descriptive."],
		limitations=["May understate certainty compared with the strongest grounded candidate."],
		confidence=0.74,
		source="cautious",
	)

	variants = [base_candidate, analytic_candidate, cautious_candidate]
	unique: list[dict[str, Any]] = []
	seen_texts: set[str] = set()
	for candidate in variants:
		if not _validate_candidate(candidate):
			candidate = _normalize_candidate(str(candidate.get("text", "")), retrieved_documents)
		text = str(candidate.get("text", "")).strip()
		if text and text not in seen_texts:
			seen_texts.add(text)
			unique.append(candidate)

	if not unique:
		unique.append(_normalize_candidate(base_text, retrieved_documents))
	return unique


def generate_candidates(
	decision_input: str,
	bias_context: dict[str, Any],
	retrieved_documents: list[dict[str, Any]],
	max_candidates: int = 5,
) -> list[dict[str, Any]]:
	"""Generate explanation candidates from retrieved context."""
	if not retrieved_documents:
		return [_candidate("INSUFFICIENT_CONTEXT")]

	context_block = _build_context(retrieved_documents)
	if not context_block.strip():
		return [_candidate("INSUFFICIENT_CONTEXT")]

	metric_type = str(bias_context.get("metric_type", "demographic_parity"))
	prompt_template = _load_prompt().replace("{metric_type}", metric_type)
	prompt = (
		f"{prompt_template}\n\n"
		f"Decision input:\n{decision_input}\n\n"
		f"Bias summary:\n{json.dumps(bias_context, ensure_ascii=True)}\n\n"
		f"Retrieved documents:\n{context_block}\n\n"
		"Generate a clear, grounded explanation using only the retrieved documents above.\n"
		"Be specific and cite the evidence you find."
	)

	return _structured_base_candidates(
		decision_input=decision_input,
		bias_context=bias_context,
		retrieved_documents=retrieved_documents,
		prompt_text=prompt,
	)
