"""Main orchestration flow for bias-aware grounded explanations."""

from __future__ import annotations

import os
import re
import time
from typing import Any

from backend.agents.critic_agent import review_candidate as review_critique
from backend.agents.explanation_agent import generate_candidates
from backend.agents.evidence_agent import review_candidate as review_evidence
from backend.agents.fairness_agent import review_candidate as review_fairness
from backend.agents.grc_agent import generate_grc
from backend.control.thinkbrake_controller import MAX_ROUNDS, decide
from backend.llm.llm_utils import get_llm_trace, reset_llm_trace
from backend.orchestrator.guard_wrapper import verify
from backend.orchestrator.retriever_wrapper import retrieve
from backend.services.feedback import feedback_adjustment as _feedback_adjustment


INVALID_DP_TERMS = ("error rate", "error rates", "false positive", "true positive")
MAX_REVIEW_CANDIDATES = int(os.getenv("MAX_REVIEW_CANDIDATES", "1"))
ENABLE_GRC_CANDIDATE = os.getenv("ENABLE_GRC_CANDIDATE", "0") == "1"
REFINEMENT_ACCEPT_THRESHOLD = float(os.getenv("REFINEMENT_ACCEPT_THRESHOLD", "0.5"))
REFINEMENT_TIMEOUT_SECONDS = float(os.getenv("REFINEMENT_TIMEOUT_SECONDS", "7.0"))
GLOBAL_PIPELINE_TIMEOUT_SECONDS = float(os.getenv("GLOBAL_PIPELINE_TIMEOUT_SECONDS", "10.0"))
DETERMINISTIC_SCORE_PENALTY = float(os.getenv("DETERMINISTIC_SCORE_PENALTY", "0.15"))
FAST_MODE = os.getenv("FAST_MODE", "0") == "1"


def _safe_number(value: Any, default: float = 0.0) -> float:
	try:
		if value is None:
			return default
		return float(value)
	except (TypeError, ValueError):
		return default


def _bias_profile(difference: float) -> dict[str, Any]:
	if difference > 0.1:
		return {
			"bias_detected": True,
			"bias_strength": "strong",
			"confidence_boost": 0.3,
		}
	if difference > 0.02:
		return {
			"bias_detected": False,
			"bias_strength": "weak",
			"confidence_boost": 0.1,
		}
	return {
		"bias_detected": False,
		"bias_strength": "none",
		"confidence_boost": 0.0,
	}


def _build_bias_context(bias_summary: dict[str, Any]) -> dict[str, Any]:
	dp = bias_summary.get("demographic_parity", {})
	male_rate = _safe_number(dp.get("Male", 0.0))
	female_rate = _safe_number(dp.get("Female", 0.0))
	assert 0.0 <= male_rate <= 1.0, f"Male rate out of bounds: {male_rate}"
	assert 0.0 <= female_rate <= 1.0, f"Female rate out of bounds: {female_rate}"
	difference = _safe_number(bias_summary.get("difference", 0.0))
	profile = _bias_profile(difference)
	return {
		"metric_type": "demographic_parity",
		"male_rate": male_rate,
		"female_rate": female_rate,
		"difference": difference,
		"bias_detected": profile["bias_detected"],
		"bias_strength": profile["bias_strength"],
		"confidence_boost": profile["confidence_boost"],
	}


def _bias_detected(bias_summary: dict[str, Any]) -> bool:
	return bool(_build_bias_context(bias_summary)["bias_detected"])


def _has_valid_numbers(bias_summary: dict[str, Any]) -> bool:
	try:
		dp = bias_summary.get("demographic_parity", {})
		male_rate = dp.get("Male") if isinstance(dp, dict) else bias_summary.get("male_rate")
		female_rate = dp.get("Female") if isinstance(dp, dict) else bias_summary.get("female_rate")
		difference = bias_summary.get("difference")
		return male_rate is not None and female_rate is not None and difference is not None
	except Exception:
		return False


def _terminology_violation(text: str, metric_type: str) -> bool:
	lowered = text.lower()
	if metric_type == "demographic_parity":
		return any(term in lowered for term in INVALID_DP_TERMS)
	return False


def _normalize_terms(text: str, metric_type: str) -> str:
	normalized = text
	if metric_type == "demographic_parity":
		normalized = normalized.replace("error rates", "selection rates")
		normalized = normalized.replace("error rate", "selection rate")
		normalized = normalized.replace("Error rates", "Selection rates")
		normalized = normalized.replace("Error rate", "Selection rate")
	return normalized


def _clean_output(text: str) -> str:
	cleaned = text.strip()
	# Extract text from JSON-wrapped LLM responses
	if cleaned.startswith("{"):
		try:
			import json as _json
			parsed = _json.loads(cleaned)
			if isinstance(parsed, dict):
				explanations = parsed.get("explanations")
				if isinstance(explanations, list) and explanations:
					cleaned = str(explanations[0]).strip()
				elif "text" in parsed:
					cleaned = str(parsed["text"]).strip()
		except Exception:
			# Try regex extraction as fallback
			match = re.search(r'"explanations"\s*:\s*\[\s*"((?:\\.|[^"\\])*)"', cleaned, re.DOTALL)
			if match:
				try:
					cleaned = bytes(match.group(1), "utf-8").decode("unicode_escape").strip()
				except Exception:
					cleaned = match.group(1).strip()
	cleaned = re.sub(r"(?im)^\s*(i will|i'll|here is|here's).*$", "", cleaned)
	cleaned = re.sub(r"(?i)\bSentence\s*\d+\s*:\s*", "", cleaned)
	lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
	return " ".join(lines).strip()


def _split_sentences(text: str) -> list[str]:
	return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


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


def _normalize_candidate(candidate: dict[str, Any], retrieved_documents: list[dict[str, Any]]) -> dict[str, Any]:
	raw_text = str(candidate.get("text", "")).strip()
	if not raw_text:
		raw_text = "INSUFFICIENT_CONTEXT"
	claims = [str(item).strip() for item in candidate.get("claims", []) if str(item).strip()]
	if not claims:
		claims = _split_sentences(raw_text)
	evidence = [str(item).strip() for item in candidate.get("evidence", []) if str(item).strip()]
	if not evidence:
		evidence = [
			str(document.get("content", "")).strip()
			for document in retrieved_documents[:2]
			if str(document.get("content", "")).strip()
		]
	return {
		"text": raw_text,
		"claims": claims,
		"evidence": evidence,
		"assumptions": [str(item).strip() for item in candidate.get("assumptions", []) if str(item).strip()],
		"limitations": [str(item).strip() for item in candidate.get("limitations", []) if str(item).strip()],
		"issues": [str(item).strip() for item in candidate.get("issues", []) if str(item).strip()],
		"confidence": _safe_number(candidate.get("confidence", 0.55), 0.55),
		"supported_claims": [str(item).strip() for item in candidate.get("supported_claims", []) if str(item).strip()],
		"unsupported_claims": [str(item).strip() for item in candidate.get("unsupported_claims", []) if str(item).strip()],
		"source": str(candidate.get("source", "normalized")),
	}


def _tokenize_claim(text: str) -> set[str]:
	return set(re.findall(r"[a-z0-9]+", text.lower()))


def _claim_similarity(a: str, b: str) -> float:
	a_tokens = _tokenize_claim(a)
	b_tokens = _tokenize_claim(b)
	if not a_tokens or not b_tokens:
		return 0.0
	intersection = len(a_tokens & b_tokens)
	union = len(a_tokens | b_tokens)
	return 0.0 if union == 0 else intersection / union


def _claim_stance(text: str) -> str:
	lowered = text.lower()
	if any(token in lowered for token in ["no strong evidence of bias", "does not indicate strong evidence", "inconclusive", "weak evidence"]):
		return "weak_bias"
	if any(token in lowered for token in ["bias exists", "is biased", "indicates bias", "meaningful fairness concern"]):
		return "strong_bias"
	return "neutral"


def _claim_conflict(claim_a: str, claim_b: str) -> bool:
	stance_a = _claim_stance(claim_a)
	stance_b = _claim_stance(claim_b)
	if stance_a == stance_b:
		return False
	if "neutral" in (stance_a, stance_b):
		return False
	return {stance_a, stance_b} == {"strong_bias", "weak_bias"}


def _reasoning_chain_weight(claims: list[str]) -> int:
	connectors = ("because", "therefore", "which indicates", "as a result", "thus", "supported by")
	weight = 0
	for claim in claims:
		lowered = claim.lower()
		if any(token in lowered for token in connectors):
			weight += 1
	return weight


def _score_breakdown(
	candidate: dict[str, Any],
	candidate_text: str,
	evidence_review: dict[str, Any],
	critic_review: dict[str, Any],
	fairness_review: dict[str, Any],
	bias_context: dict[str, Any],
) -> dict[str, float]:
	claims = [str(item).strip() for item in candidate.get("claims", []) if str(item).strip()]
	evidence_items = [str(item).strip() for item in candidate.get("evidence", []) if str(item).strip()]
	limitations = [str(item).strip() for item in candidate.get("limitations", []) if str(item).strip()]
	base = (
		float(evidence_review.get("confidence", 0.5))
		+ float(fairness_review.get("confidence", 0.5))
	) / 2.0
	penalty = 0.0
	penalty += 0.05 * len(critic_review.get("issues", []))
	penalty += 0.05 * len(evidence_review.get("unsupported_claims", []))
	penalty += 0.05 * len(evidence_review.get("weak_claims", []))
	if not claims:
		penalty += 0.12
	if not evidence_items:
		penalty += 0.12
	if len(claims) < 2:
		penalty += 0.05
	if len(evidence_items) < 2:
		penalty += 0.05
	if _terminology_violation(candidate_text, str(bias_context.get("metric_type", ""))):
		penalty += 0.05
	# Penalize deterministic candidates so LLM candidates are preferred
	candidate_source = str(candidate.get("source", ""))
	if candidate_source.startswith("deterministic"):
		penalty += DETERMINISTIC_SCORE_PENALTY
	# Apply feedback adjustments (subtracted from score, so negative adjustment = bonus)
	penalty -= _feedback_adjustment(claims)
	structure_bonus = -0.02 if limitations else 0.0
	depth_score = len(claims) + len(evidence_items)
	depth_reward = min(0.08, 0.015 * depth_score)
	chain_reward = min(0.05, 0.02 * _reasoning_chain_weight(claims))
	agreement_bonus = 0.03 if not critic_review.get("issues") else 0.0
	bias_boost = float(bias_context.get("confidence_boost", 0.0))
	raw_score = base - penalty + structure_bonus + depth_reward + chain_reward + agreement_bonus + bias_boost
	return {
		"base": round(base, 4),
		"penalty": round(penalty, 4),
		"structure_bonus": round(structure_bonus, 4),
		"depth_reward": round(depth_reward, 4),
		"chain_reward": round(chain_reward, 4),
		"agreement_bonus": round(agreement_bonus, 4),
		"bias_boost": round(bias_boost, 4),
		"raw_score": round(raw_score, 4),
		"depth_score": float(depth_score),
	}


def _enforce_consistency(text: str, bias_detected: bool) -> str:
	updated = text
	lowered = updated.lower()
	says_bias = "bias exists" in lowered or "is biased" in lowered
	if bias_detected and not says_bias:
		updated = re.sub(r"\b[Bb]ias does not exist\b", "Bias exists", updated)
		updated = re.sub(r"\b[Nn]o bias\b", "Bias exists", updated)
	elif not bias_detected and says_bias:
		updated = re.sub(r"\b[Bb]ias exists\b", "No strong evidence of bias", updated)
		updated = re.sub(
			r"\bis biased\b",
			"may indicate a weak or inconclusive difference",
			updated,
			flags=re.IGNORECASE,
		)
	return updated


def _enforce_weak_language(text: str, bias_strength: str) -> str:
	updated = text
	if bias_strength == "weak":
		if "bias exists" in updated.lower():
			updated = re.sub(r"\b[Bb]ias exists\b", "No strong evidence of bias", updated)
		if "is biased" in updated.lower():
			updated = re.sub(
				r"\bis biased\b",
				"may indicate a weak or inconclusive difference",
				updated,
				flags=re.IGNORECASE,
			)
		if "uncertain" not in updated.lower() and "no strong evidence" not in updated.lower():
			updated = updated.rstrip()
			if not updated.endswith((".", "!", "?")):
				updated += "."
			updated += " This difference is small and does not provide strong evidence of bias."
	return updated


def _dedupe_warnings(warnings: list[str]) -> list[str]:
	return list(dict.fromkeys(warnings))


def _candidate_score(
	candidate: dict[str, Any],
	candidate_text: str,
	evidence_review: dict[str, Any],
	critic_review: dict[str, Any],
	fairness_review: dict[str, Any],
	bias_summary: dict[str, Any],
	bias_context: dict[str, Any],
) -> float:
	_ = bias_summary
	breakdown = _score_breakdown(
		candidate=candidate,
		candidate_text=candidate_text,
		evidence_review=evidence_review,
		critic_review=critic_review,
		fairness_review=fairness_review,
		bias_context=bias_context,
	)
	score = breakdown["raw_score"]
	return round(max(0.1, min(1.0, score)), 4)


def _bias_summary_document(bias_context: dict[str, Any]) -> dict[str, Any]:
	return {
		"type": "bias_summary",
		"source": "bias_summary",
		"content": (
			f"{bias_context.get('metric_type', 'demographic_parity')} positive outcome rates: "
			f"male selection rate is {bias_context.get('male_rate', 0.0)}, "
			f"female selection rate is {bias_context.get('female_rate', 0.0)}, "
			f"difference is {bias_context.get('difference', 0.0)}."
		),
	}


def _synthesize_candidates(
	scored_candidates: list[dict[str, Any]],
	retrieved_documents: list[dict[str, Any]],
	bias_context: dict[str, Any],
	decision_input: str = "",
) -> dict[str, Any]:
	top_candidates = scored_candidates[: min(3, len(scored_candidates))]
	if not top_candidates:
		return {
			"text": "INSUFFICIENT_CONTEXT",
			"confidence": 0.0,
			"claims": [],
			"evidence": [],
			"assumptions": [],
			"limitations": [],
			"source_candidate_ids": [],
			"conflicts": [],
			"cluster_count": 0,
			"resolution_notes": [],
		}

	metric_type = str(bias_context.get("metric_type", "demographic_parity"))
	male_rate = float(bias_context.get("male_rate", 0.0))
	female_rate = float(bias_context.get("female_rate", 0.0))
	difference = float(bias_context.get("difference", 0.0))

	evidence: list[str] = []
	assumptions: list[str] = []
	limitations: list[str] = []
	conflicts: list[str] = []

	claim_records: list[dict[str, Any]] = []
	for item in top_candidates:
		candidate = dict(item.get("candidate", {}))
		candidate_id = int(item.get("candidate_id", 0))
		candidate_score = float(item.get("score", 0.0))
		evidence_conf = float(dict(item.get("evidence_review", {})).get("confidence", 0.5))
		claim_weight = round((0.7 * candidate_score) + (0.3 * evidence_conf), 4)
		score_breakdown = dict(item.get("score_breakdown", {}))
		consistency_hint = max(
			0.0,
			min(
				1.0,
				0.5 + float(score_breakdown.get("agreement_bonus", 0.0)) - float(score_breakdown.get("penalty", 0.0)),
			),
		)
		claim_bindings = list(candidate.get("claim_bindings", []))
		binding_by_claim = {
			str(binding.get("claim", "")).strip(): dict(binding)
			for binding in claim_bindings
			if str(binding.get("claim", "")).strip()
		}
		source_trust = float(candidate.get("source_trust_score", 0.0))

		for claim in candidate.get("claims", []):
			claim_text = str(claim).strip()
			if claim_text:
				binding = binding_by_claim.get(claim_text, {})
				evidence_items = list(binding.get("evidence", []))
				evidence_count = len(evidence_items)
				local_trust = (
					sum(1 for ev in evidence_items if bool(ev.get("is_trusted", False))) / float(evidence_count)
					if evidence_count > 0
					else source_trust
				)
				claim_records.append(
					{
						"text": claim_text,
						"candidate_id": candidate_id,
						"weight": claim_weight,
						"stance": _claim_stance(claim_text),
						"evidence_count": evidence_count,
						"source_trust": round(local_trust, 4),
						"consistency": round(consistency_hint, 4),
					}
				)

		for piece in candidate.get("evidence", []):
			piece_text = str(piece).strip()
			if piece_text and piece_text not in evidence:
				evidence.append(piece_text)
		for item_text in candidate.get("assumptions", []):
			text = str(item_text).strip()
			if text and text not in assumptions:
				assumptions.append(text)
		for item_text in candidate.get("limitations", []):
			text = str(item_text).strip()
			if text and text not in limitations:
				limitations.append(text)

	clusters: list[dict[str, Any]] = []
	for record in claim_records:
		placed = False
		for cluster in clusters:
			if _claim_similarity(record["text"], cluster["representative"]) >= 0.55:
				cluster["items"].append(record)
				total_weight = sum(float(item["weight"]) for item in cluster["items"])
				if float(record["weight"]) >= float(cluster["best_weight"]):
					cluster["representative"] = str(record["text"])
					cluster["best_weight"] = float(record["weight"])
				cluster["cluster_weight"] = round(total_weight / len(cluster["items"]), 4)
				placed = True
				break
		if not placed:
			clusters.append(
				{
					"representative": str(record["text"]),
					"items": [record],
					"best_weight": float(record["weight"]),
					"cluster_weight": float(record["weight"]),
				}
			)

	resolved_claims: list[str] = []
	resolution_notes: list[str] = []
	contrast_pairs: list[dict[str, str]] = []
	claim_graph_nodes: list[dict[str, Any]] = []
	claim_graph_edges: list[dict[str, Any]] = []

	def _conflict_choice_score(record: dict[str, Any]) -> float:
		evidence_score = min(1.0, float(record.get("evidence_count", 0)) / 3.0)
		return (
			0.45 * float(record.get("weight", 0.0))
			+ 0.25 * evidence_score
			+ 0.20 * float(record.get("source_trust", 0.0))
			+ 0.10 * float(record.get("consistency", 0.0))
		)

	# Build graph nodes from semantic claim clusters.
	for index, cluster in enumerate(clusters, start=1):
		items = list(cluster["items"])
		if not items:
			continue
		best_item = max(items, key=_conflict_choice_score)
		best_score = _conflict_choice_score(best_item)
		stance_scores: dict[str, float] = {}
		for item in items:
			stance = str(item.get("stance", "neutral"))
			stance_scores[stance] = stance_scores.get(stance, 0.0) + _conflict_choice_score(item)
		node_stance = max(stance_scores.items(), key=lambda pair: pair[1])[0] if stance_scores else "neutral"
		claim_graph_nodes.append(
			{
				"id": index,
				"text": str(best_item.get("text", "")).strip(),
				"score": round(best_score, 4),
				"stance": node_stance,
				"candidate_id": int(best_item.get("candidate_id", 0)),
				"evidence_count": int(best_item.get("evidence_count", 0)),
				"source_trust": round(float(best_item.get("source_trust", 0.0)), 4),
				"consistency": round(float(best_item.get("consistency", 0.0)), 4),
				"cluster_size": len(items),
			}
		)

	conflict_pairs: set[tuple[int, int]] = set()
	for left in range(len(claim_graph_nodes)):
		for right in range(left + 1, len(claim_graph_nodes)):
			node_a = claim_graph_nodes[left]
			node_b = claim_graph_nodes[right]
			text_a = str(node_a.get("text", ""))
			text_b = str(node_b.get("text", ""))
			if _claim_conflict(text_a, text_b):
				pair = (int(node_a["id"]), int(node_b["id"]))
				conflict_pairs.add(pair)
				claim_graph_edges.append(
					{
						"source": pair[0],
						"target": pair[1],
						"type": "conflict",
						"weight": round(min(float(node_a["score"]), float(node_b["score"])), 4),
						"reason": "opposing_stance",
					}
				)
			elif _claim_similarity(text_a, text_b) >= 0.55:
				claim_graph_edges.append(
					{
						"source": int(node_a["id"]),
						"target": int(node_b["id"]),
						"type": "support",
						"weight": round(_claim_similarity(text_a, text_b), 4),
						"reason": "semantic_overlap",
					}
				)

	# Global selection over graph with conflict constraints.
	selected_node_ids: set[int] = set()
	selection_notes: list[str] = []
	sorted_nodes = sorted(claim_graph_nodes, key=lambda node: float(node.get("score", 0.0)), reverse=True)
	for node in sorted_nodes:
		node_id = int(node["id"])
		node_score = float(node.get("score", 0.0))
		conflicting_selected = [
			selected_id
			for selected_id in list(selected_node_ids)
			if (min(node_id, selected_id), max(node_id, selected_id)) in conflict_pairs
		]
		if not conflicting_selected:
			selected_node_ids.add(node_id)
			selection_notes.append(f"selected(node={node_id}, score={node_score:.2f}, reason=non_conflicting)")
			continue
		selected_conflicting_scores = [
			next(float(item.get("score", 0.0)) for item in claim_graph_nodes if int(item["id"]) == selected_id)
			for selected_id in conflicting_selected
		]
		if selected_conflicting_scores and node_score > (max(selected_conflicting_scores) + 0.12):
			for selected_id in conflicting_selected:
				selected_node_ids.discard(selected_id)
				selection_notes.append(
					f"replaced(node={selected_id}, by={node_id}, reason=higher_conflict_score)"
				)
			selected_node_ids.add(node_id)
			selection_notes.append(f"selected(node={node_id}, score={node_score:.2f}, reason=conflict_override)")

	selected_nodes = [
		node for node in sorted_nodes if int(node.get("id", 0)) in selected_node_ids
	]
	resolved_claims = [str(node.get("text", "")).strip() for node in selected_nodes if str(node.get("text", "")).strip()]

	for selected in selected_nodes:
		selected_id = int(selected["id"])
		selected_score = float(selected.get("score", 0.0))
		conflicting_unselected = [
			node
			for node in sorted_nodes
			if int(node.get("id", 0)) not in selected_node_ids
			and (min(selected_id, int(node.get("id", 0))), max(selected_id, int(node.get("id", 0)))) in conflict_pairs
		]
		if not conflicting_unselected:
			resolution_notes.append(
				f"global_consensus_kept(node={selected_id}, score={selected_score:.2f})"
			)
			continue
		alternative = max(conflicting_unselected, key=lambda node: float(node.get("score", 0.0)))
		alternative_id = int(alternative.get("id", 0))
		alternative_score = float(alternative.get("score", 0.0))
		contrast_pairs.append(
			{
				"preferred": str(selected.get("text", "")).strip(),
				"alternative": str(alternative.get("text", "")).strip(),
			}
		)
		conflicts.append(
			"Conflict resolved by grounded claim scoring: "
			+ f"kept node {selected_id} (score {selected_score:.2f}, evidence_count={int(selected.get('evidence_count', 0))}, source_trust={float(selected.get('source_trust', 0.0)):.2f}) "
			+ f"over node {alternative_id} (score {alternative_score:.2f})."
		)
		resolution_notes.append(
			f"global_conflict_resolved(preferred={selected_id}, alternative={alternative_id}, delta={(selected_score - alternative_score):.2f})"
		)

	clustered_weights = {
		str(cluster["representative"]): float(cluster["cluster_weight"])
		for cluster in clusters
	}
	ranked_claims = sorted(
		resolved_claims,
		key=lambda claim: clustered_weights.get(claim, 0.0),
		reverse=True,
	)
	claims = ranked_claims[:4]

	if not evidence:
		evidence = [
			str(document.get("content", "")).strip()
			for document in retrieved_documents[:2]
			if str(document.get("content", "")).strip()
		]

	primary_evidence = evidence[0] if evidence else "the retrieved evidence"
	secondary_evidence = evidence[1] if len(evidence) > 1 else "the bias summary"

	# --- Use best candidate's actual reasoning text, NOT a static template ---
	best_candidate_obj = top_candidates[0].get("candidate", {}) if top_candidates else {}
	best_candidate_text = str(best_candidate_obj.get("text", "")).strip()

	if best_candidate_text and best_candidate_text != "INSUFFICIENT_CONTEXT":
		# Use the best candidate's own reasoning as the base
		text = best_candidate_text
	else:
		# Minimal fallback only when no candidate text exists at all
		text = (
			f"Male selection rate is {male_rate:.2f}, female selection rate is {female_rate:.2f}, "
			f"and the difference is {difference:.2f}."
		)

	return {
		"text": text,
		"confidence": round(min(1.0, 0.7 + 0.06 * len(claims) + 0.04 * len(evidence) + (0.03 * len(contrast_pairs))), 2),
		"claims": claims[:5],
		"evidence": evidence[:5],
		"assumptions": assumptions[:5],
		"limitations": limitations[:5],
		"source_candidate_ids": [int(item.get("candidate_id", 0)) for item in top_candidates],
		"conflicts": conflicts,
		"contrast_pairs": contrast_pairs[:4],
		"claim_graph": {
			"nodes": claim_graph_nodes,
			"edges": claim_graph_edges,
			"selected_node_ids": sorted(selected_node_ids),
			"selection_notes": selection_notes[:12],
		},
		"cluster_count": len(clusters),
		"resolution_notes": resolution_notes[:8],
	}


def _supporting_documents(
	retrieved_documents: list[dict[str, Any]],
	bias_context: dict[str, Any],
) -> list[dict[str, Any]]:
	return [*retrieved_documents, _bias_summary_document(bias_context)]


def _evidence_used(
	retrieved_documents: list[dict[str, Any]],
	bias_context: dict[str, Any],
) -> list[dict[str, Any]]:
	items: list[dict[str, Any]] = []
	for document in _supporting_documents(retrieved_documents, bias_context):
		items.append(
			{
				"type": document.get("type"),
				"source": document.get("source"),
				"content": document.get("content"),
			}
		)
	return items


def _trace_documents(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
	items: list[dict[str, Any]] = []
	for document in documents:
		items.append(
			{
				"type": document.get("type"),
				"source": document.get("source"),
				"content": document.get("content"),
			}
		)
	return items


def _trace_review(review: dict[str, Any]) -> dict[str, Any]:
	return {
		"text": str(review.get("text", "")).strip(),
		"claims": [str(claim) for claim in review.get("claims", [])],
		"evidence": [str(item) for item in review.get("evidence", [])],
		"assumptions": [str(item) for item in review.get("assumptions", [])],
		"limitations": [str(item) for item in review.get("limitations", [])],
		"issues": [str(issue) for issue in review.get("issues", [])],
		"confidence": round(float(review.get("confidence", 0.0)), 2),
		"supported_claims": [str(claim) for claim in review.get("supported_claims", [])],
		"weak_claims": [str(claim) for claim in review.get("weak_claims", [])],
		"unsupported_claims": [str(claim) for claim in review.get("unsupported_claims", [])],
		"claim_reviews": [dict(item) for item in review.get("claim_reviews", [])],
		"is_grounded": bool(review.get("is_grounded", False)),
	}


def _claim_support_level(review: dict[str, Any], claim: str) -> str:
	for item in review.get("claim_reviews", []):
		if str(item.get("claim", "")).strip() == claim:
			return str(item.get("support_level", "weak"))
	return "weak"


def _claim_evidence_ids(review: dict[str, Any], claim: str) -> list[int]:
	for item in review.get("claim_reviews", []):
		if str(item.get("claim", "")).strip() == claim:
			return [int(value) for value in item.get("evidence_ids", []) if str(value).strip()]
	return []


def _is_trusted_source(source: str) -> bool:
	lowered = source.strip().lower()
	if not lowered:
		return False
	if lowered in {"unknown", "generated", "model"}:
		return False
	if lowered.startswith("http"):
		return True
	return ".txt" in lowered or "knowledge" in lowered or "dataset" in lowered


def _confidence_components(
	selected: dict[str, Any],
	synthesis: dict[str, Any],
	guard_result: dict[str, Any],
	reject_votes: int,
	candidate_count: int,
) -> dict[str, float]:
	grounding = min(
		float(selected.get("score", 0.0)),
		float(selected.get("evidence_review", {}).get("confidence", 0.0)),
		float(selected.get("critic_review", {}).get("confidence", 0.0)),
		float(selected.get("fairness_review", {}).get("confidence", 0.0)),
		float(synthesis.get("confidence", 0.0)),
		float(guard_result.get("confidence", 0.0)),
	)
	candidate_payload = dict(selected.get("candidate", {}))
	bindings = list(candidate_payload.get("claim_bindings", []))
	total_claims = max(1, len(bindings))
	bound_claims = sum(1 for binding in bindings if list(binding.get("evidence", [])))
	coverage = bound_claims / float(total_claims)
	grounding_status = dict(candidate_payload.get("grounding_status", {}))
	supported_claims = int(grounding_status.get("supported_claims", 0))
	strong_support_ratio = supported_claims / float(total_claims)
	source_trust_score = float(candidate_payload.get("source_trust_score", 0.0))
	coverage_component = max(0.0, min(1.0, coverage * (0.6 + (0.4 * strong_support_ratio)) * max(0.2, source_trust_score)))
	consistency_base = 1.0 if candidate_count <= 0 else (1.0 - min(1.0, reject_votes / float(candidate_count)))
	conflict_penalty = min(0.3, 0.08 * len(list(synthesis.get("conflicts", []))))
	consistency = max(0.0, consistency_base - conflict_penalty)
	final_confidence = max(0.0, min(1.0, min(grounding, coverage_component, consistency)))
	final_confidence = max(0.15, final_confidence)  # Floor instead of artificial smoothing
	return {
		"grounding": round(grounding, 4),
		"coverage": round(coverage_component, 4),
		"consistency": round(consistency, 4),
		"source_trust": round(source_trust_score, 4),
		"final": round(final_confidence, 4),
	}


def _ground_candidate(
	candidate: dict[str, Any],
	evidence_review: dict[str, Any],
	retrieved_documents: list[dict[str, Any]],
	) -> dict[str, Any] | None:
	claims = [str(item).strip() for item in candidate.get("claims", []) if str(item).strip()]
	supported_claims: list[str] = []
	weak_claims: list[str] = []
	unsupported_claims: list[str] = []
	claim_evidence_links: list[dict[str, Any]] = []
	claim_bindings: list[dict[str, Any]] = []
	trusted_reference_count = 0
	total_reference_count = 0
	for claim in claims:
		support_level = _claim_support_level(evidence_review, claim)
		evidence_ids = _claim_evidence_ids(evidence_review, claim)
		valid_evidence_ids = [
			evidence_id
			for evidence_id in evidence_ids
			if 1 <= evidence_id <= len(retrieved_documents)
		]
		if not valid_evidence_ids:
			support_level = "unsupported"

		binding_evidence: list[dict[str, Any]] = []
		for evidence_id in valid_evidence_ids:
			document = retrieved_documents[evidence_id - 1]
			source = str(document.get("source", "")).strip()
			is_trusted = _is_trusted_source(source)
			if is_trusted:
				trusted_reference_count += 1
			total_reference_count += 1
			binding_evidence.append(
				{
					"evidence_id": evidence_id,
					"source": source,
					"type": str(document.get("type", "")),
					"content": str(document.get("content", "")).strip(),
					"is_trusted": is_trusted,
				}
			)

		if support_level in {"strong", "weak"} and not any(item.get("is_trusted") for item in binding_evidence):
			support_level = "weak" if support_level == "strong" else "unsupported"
		claim_evidence_links.append(
			{
				"claim": claim,
				"support_level": support_level,
				"evidence_ids": valid_evidence_ids,
			}
		)
		claim_bindings.append(
			{
				"claim": claim,
				"support_level": support_level,
				"evidence": binding_evidence,
			}
		)
		if support_level == "strong":
			supported_claims.append(claim)
		elif support_level == "weak":
			weak_claims.append(claim)
		else:
			unsupported_claims.append(claim)

	if not supported_claims and not weak_claims:
		return None

	weak_claims_trimmed = 0
	if weak_claims:
		max_weak_claims = max(1, (len(supported_claims) * 2) if supported_claims else 2)
		if len(weak_claims) > max_weak_claims:
			weak_binding_scores: dict[str, float] = {}
			for binding in claim_bindings:
				claim = str(binding.get("claim", "")).strip()
				if claim not in weak_claims:
					continue
				evidence_items = list(binding.get("evidence", []))
				evidence_count = len(evidence_items)
				trust = (
					sum(1 for ev in evidence_items if bool(ev.get("is_trusted", False))) / float(evidence_count)
					if evidence_count > 0
					else 0.0
				)
				weak_binding_scores[claim] = (0.7 * min(1.0, evidence_count / 3.0)) + (0.3 * trust)
			weak_claims_sorted = sorted(
				weak_claims,
				key=lambda claim: weak_binding_scores.get(claim, 0.0),
				reverse=True,
			)
			kept_weak = weak_claims_sorted[:max_weak_claims]
			weak_claims_trimmed = max(0, len(weak_claims) - len(kept_weak))
			weak_claims = kept_weak
			for link in claim_evidence_links:
				if link.get("claim") not in weak_claims and str(link.get("support_level", "")) == "weak":
					link["support_level"] = "unsupported"
			for binding in claim_bindings:
				if binding.get("claim") not in weak_claims and str(binding.get("support_level", "")) == "weak":
					binding["support_level"] = "unsupported"
			unsupported_claims.extend([claim for claim in weak_claims_sorted[max_weak_claims:] if claim not in unsupported_claims])

	grounded_claims = list(dict.fromkeys([*supported_claims, *weak_claims]))
	grounded_evidence: list[str] = []
	for evidence_id in {evidence_id for link in claim_evidence_links for evidence_id in link["evidence_ids"]}:
		if 1 <= evidence_id <= len(retrieved_documents):
			content = str(retrieved_documents[evidence_id - 1].get("content", "")).strip()
			if content and content not in grounded_evidence:
				grounded_evidence.append(content)

	filtered_candidate = dict(candidate)
	filtered_candidate["claims"] = grounded_claims
	filtered_candidate["evidence"] = grounded_evidence
	filtered_candidate["claim_evidence_links"] = claim_evidence_links
	filtered_candidate["claim_bindings"] = claim_bindings
	filtered_candidate["unsupported_claims"] = unsupported_claims
	filtered_candidate["weak_claims"] = weak_claims
	filtered_candidate["supported_claims"] = supported_claims
	filtered_candidate["source_trust_score"] = (
		float(trusted_reference_count) / float(total_reference_count)
		if total_reference_count > 0
		else 0.0
	)
	filtered_candidate["grounding_status"] = {
		"supported_claims": len(supported_claims),
		"weak_claims": len(weak_claims),
		"unsupported_claims": len(unsupported_claims),
		"evidence_coverage": len(grounded_evidence),
		"bound_claims": sum(1 for binding in claim_bindings if binding.get("evidence")),
		"weak_claims_trimmed": weak_claims_trimmed,
	}
	if unsupported_claims and not (supported_claims or weak_claims):
		return None
	if not filtered_candidate["evidence"]:
		return None
	return filtered_candidate


def _trace_roundtable(
	scored_candidates: list[dict[str, Any]],
	selected_candidate_id: int | None = None,
	reject_votes: int = 0,
) -> dict[str, Any]:
	candidates: list[dict[str, Any]] = []
	for rank, item in enumerate(scored_candidates, start=1):
		candidate = item.get("candidate", {})
		candidates.append(
			{
				"candidate_id": int(item.get("candidate_id", rank)),
				"rank": rank,
				"text": str(candidate.get("text", "")).strip(),
				"score": round(float(item.get("score", 0.0)), 2),
				"score_breakdown": dict(item.get("score_breakdown", {})),
				"confidence": round(float(item.get("confidence", 0.0)), 2),
				"warnings": [str(warning) for warning in item.get("warnings", [])],
				"critic_review": _trace_review(dict(item.get("critic_review", {}))),
				"evidence_review": _trace_review(dict(item.get("evidence_review", {}))),
				"fairness_review": _trace_review(dict(item.get("fairness_review", {}))),
				"grounding_status": dict(item.get("candidate", {}).get("grounding_status", {})),
				"source_trust_score": float(item.get("candidate", {}).get("source_trust_score", 0.0)),
				"claim_evidence_links": [dict(link) for link in item.get("candidate", {}).get("claim_evidence_links", [])],
				"claim_bindings": [dict(binding) for binding in item.get("candidate", {}).get("claim_bindings", [])],
			}
		)
	return {
		"candidate_count": len(candidates),
		"selected_candidate_id": selected_candidate_id,
		"reject_votes": reject_votes,
		"candidates": candidates,
	}


def _trace_halluguard(guard_result: dict[str, Any] | None = None) -> dict[str, Any]:
	guard_result = guard_result or {}
	claims = [str(claim) for claim in guard_result.get("claims", [])]
	supported = [bool(value) for value in guard_result.get("supported", [])]
	return {
		"claims": claims,
		"supported": supported,
		"confidence": round(float(guard_result.get("confidence", 0.0)), 2),
		"warning": guard_result.get("warning"),
		"is_acceptable": bool(guard_result.get("is_acceptable", False)),
		"should_reject": bool(guard_result.get("should_reject", False)),
	}


def _trace_thinkbrake(action: str, reason: str, round_number: int) -> dict[str, Any]:
	return {
		"action": action,
		"reason": reason,
		"round_number": round_number,
		"max_rounds": MAX_ROUNDS,
	}


def _trace_template(base_k: int) -> dict[str, Any]:
	return {
		"rounds": 0,
		"agents_used": ["grc", "critic", "evidence", "fairness"],
		"llm": [],
		"bias": {},
		"rag": {
			"used_k": base_k,
			"retried": False,
			"is_sufficient": False,
			"coverage": {},
			"documents": [],
		},
		"roundtable": _trace_roundtable([]),
		"synthesis": {},
		"halluguard": _trace_halluguard(),
		"thinkbrake": _trace_thinkbrake("pending", "not_evaluated", 0),
	}


def _attach_llm_trace(trace: dict[str, Any]) -> dict[str, Any]:
	trace["llm"] = get_llm_trace()
	return trace


def _fallback_confidence(
	bias_strength: str,
	has_retrieval_support: bool,
) -> float:
	if not has_retrieval_support:
		return 0.24
	if bias_strength == "strong":
		return 0.46
	if bias_strength == "weak":
		return 0.39
	return 0.34


def _fallback_explanation(
	bias_context: dict[str, Any],
	retrieved_documents: list[dict[str, Any]],
	reason: str,
	decision_input: str = "",
) -> str:
	male_rate = bias_context.get("male_rate", 0.0)
	female_rate = bias_context.get("female_rate", 0.0)
	difference = bias_context.get("difference", 0.0)
	bias_strength = str(bias_context.get("bias_strength", "none"))

	if bias_strength == "strong":
		bias_sentence = "The deterministic bias signal indicates a strong disparity that should be treated as a meaningful fairness concern."
	elif bias_strength == "weak":
		bias_sentence = "The deterministic bias signal is weak, so the system should explain cautiously rather than claim strong evidence of bias."
	else:
		bias_sentence = "The deterministic bias signal does not show strong evidence of disparity."

	if retrieved_documents:
		source_summaries = [
			f"{document.get('type', 'document')} from {document.get('source', 'knowledge base')}"
			for document in retrieved_documents[:3]
		]
		evidence_sentence = (
			"Retrieved support includes "
			+ ", ".join(source_summaries)
			+ "."
		)
	else:
		evidence_sentence = (
			"Retrieved support was limited, so this output relies mainly on the dataset-level bias summary."
		)

	query_note = f' In the context of "{decision_input}",' if decision_input else ""
	return (
		f"Male selection rate is {male_rate:.2f}, female selection rate is {female_rate:.2f}, and the difference is {difference:.2f}. "
		f"{query_note} {bias_sentence} {evidence_sentence} "
		f"Confidence is reduced because full multi-agent verification did not complete ({reason})."
	)


def build_transparency_fallback(
	decision_input: str,
	bias_summary: dict[str, Any],
	reason: str,
	base_k: int = 3,
	retry_k: int = 6,
) -> dict[str, Any]:
	reset_llm_trace()
	trace = _trace_template(base_k)
	warnings = [
		f"Transparency fallback mode: {reason}",
		"Full multi-agent generation did not complete.",
	]

	if not _has_valid_numbers(bias_summary):
		trace["thinkbrake"] = _trace_thinkbrake("reject", "insufficient_bias_summary", 0)
		return {
			"explanation": (
				"The system does not have enough numeric bias evidence to produce a reliable explanation."
			),
			"confidence": 0.0,
			"bias_detected": False,
			"evidence_used": [],
			"warnings": _dedupe_warnings([*warnings, "Insufficient numeric evidence to assess bias"]),
			"trace": _attach_llm_trace(trace),
		}

	bias_context = _build_bias_context(bias_summary)
	trace["bias"] = dict(bias_context)

	retrieval_result = retrieve(decision_input, top_k=base_k, retry_k=retry_k)
	retrieved_documents = list(retrieval_result.get("documents", []))
	trace["rag"] = {
		"used_k": int(retrieval_result.get("used_k", base_k)),
		"retried": bool(retrieval_result.get("retried", False)),
		"is_sufficient": bool(retrieval_result.get("is_sufficient", False)),
		"coverage": dict(retrieval_result.get("coverage", {})),
		"documents": _trace_documents(retrieved_documents),
	}

	fallback_candidate_text = _deterministic_candidate(
		retrieved_documents=retrieved_documents,
		bias_context=bias_context,
		cautious=True,
		decision_input=decision_input,
	)
	fallback_confidence = _fallback_confidence(
		bias_strength=str(bias_context.get("bias_strength", "none")),
		has_retrieval_support=bool(retrieved_documents),
	)
	trace["roundtable"] = {
		"candidate_count": 1,
		"selected_candidate_id": 1,
		"reject_votes": 0,
		"candidates": [
			{
				"candidate_id": 1,
				"rank": 1,
				"text": fallback_candidate_text,
				"score": round(fallback_confidence, 2),
				"confidence": round(fallback_confidence, 2),
				"warnings": ["Generated in transparency fallback mode."],
				"critic_review": _trace_review({"issues": [], "confidence": 0.6}),
				"evidence_review": _trace_review({"issues": [], "confidence": 0.55, "is_grounded": bool(retrieved_documents)}),
				"fairness_review": _trace_review({"issues": [], "confidence": 0.7}),
			}
		],
	}
	trace["halluguard"] = {
		**_trace_halluguard(),
		"claims": [claim.strip() for claim in re.split(r"(?<=[.!?])\s+", fallback_candidate_text) if claim.strip()],
		"supported": [True, True, bool(retrieved_documents)],
		"confidence": 0.58 if retrieved_documents else 0.24,
		"warning": "Generated in transparency fallback mode because the full LLM path did not finish.",
	}
	trace["thinkbrake"] = _trace_thinkbrake(
		"warn" if retrieved_documents else "reject",
		"transparency_fallback_mode",
		0,
	)

	explanation = _fallback_explanation(
		bias_context=bias_context,
		retrieved_documents=retrieved_documents,
		reason=reason,
		decision_input=decision_input,
	)
	confidence = fallback_confidence
	if not retrieval_result.get("is_sufficient", False):
		warnings.append("Retrieved context is incomplete, so transparency mode is using partial evidence.")

	return {
		"explanation": explanation,
		"confidence": confidence,
		"bias_detected": bool(bias_context.get("bias_detected", False)),
		"evidence_used": _evidence_used(retrieved_documents, bias_context),
		"warnings": _dedupe_warnings(warnings),
		"trace": _attach_llm_trace(trace),
	}


def _rejection_result(
	bias_summary: dict[str, Any],
	warnings: list[str],
	trace: dict[str, Any],
	retrieved_documents: list[dict[str, Any]] | None = None,
	bias_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
	evidence_items: list[dict[str, Any]] = []
	if retrieved_documents is not None and bias_context is not None:
		evidence_items = _evidence_used(retrieved_documents, bias_context)
	return {
		"explanation": "INSUFFICIENT_CONTEXT",
		"confidence": 0.0,
		"bias_detected": _bias_detected(bias_summary),
		"evidence_used": evidence_items,
		"warnings": _dedupe_warnings(warnings),
		"trace": _attach_llm_trace(trace),
	}


def _acceptance_result(
	explanation: str,
	final_confidence: float,
	bias_summary: dict[str, Any],
	retrieved_documents: list[dict[str, Any]],
	bias_context: dict[str, Any],
	warnings: list[str],
	trace: dict[str, Any],
) -> dict[str, Any]:
	if explanation == "INSUFFICIENT_CONTEXT":
		return _rejection_result(bias_summary, warnings, trace)
	explanation = _enforce_weak_language(explanation, str(bias_context.get("bias_strength", "none")))
	explanation = _enforce_consistency(explanation, bool(bias_context.get("bias_detected", False)))
	if str(bias_context.get("bias_strength", "none")) == "weak":
		final_confidence = min(final_confidence, 0.65)
	if final_confidence < 0.5:
		warnings.append("Low confidence explanation")
	return {
		"explanation": explanation,
		"confidence": round(max(0.0, min(1.0, final_confidence)), 2),
		"bias_detected": bool(bias_context.get("bias_detected", False)),
		"evidence_used": _evidence_used(retrieved_documents, bias_context),
		"warnings": _dedupe_warnings(warnings),
		"trace": _attach_llm_trace(trace),
	}


def _deterministic_candidate(
	retrieved_documents: list[dict[str, Any]],
	bias_context: dict[str, Any],
	cautious: bool = False,
	decision_input: str = "",
) -> str:
	male_rate = float(bias_context.get("male_rate", 0.0))
	female_rate = float(bias_context.get("female_rate", 0.0))
	difference = float(bias_context.get("difference", 0.0))

	# Build evidence citation from actual document content.
	evidence_quotes: list[str] = []
	for document in retrieved_documents[:3]:
		content = str(document.get("content", "")).strip()
		if content:
			evidence_quotes.append(content)

	if cautious:
		conclusion_clause = (
			"which does not yet indicate strong evidence of bias"
			if difference <= 0.02
			else "which may indicate potential bias, though the explanation should remain cautious until the evidence is verified"
		)
	else:
		conclusion_clause = (
			"which indicates that bias exists in these selection rates"
			if bool(bias_context.get("bias_detected", False))
			else "which does not indicate strong evidence of bias"
		)

	# Build evidence grounding sentence with actual quoted content.
	grounding = (
		f'This conclusion is supported by retrieved evidence: "{evidence_quotes[0]}"'
		if evidence_quotes
		else "This conclusion is based on the dataset-level bias summary"
	)
	if len(evidence_quotes) >= 2:
		grounding += f', and further supported by the finding that "{evidence_quotes[1]}"'

	query_note = f' Regarding "{decision_input}":' if decision_input else ""
	return (
		f"Male selection rate is {male_rate:.2f}, female selection rate is {female_rate:.2f}, "
		f"and the difference is {difference:.2f}, {conclusion_clause}."
		f"{query_note} "
		f"{grounding}."
	)


def _grc_consensus(
	decision_input: str,
	retrieved_documents: list[dict[str, Any]],
	bias_context: dict[str, Any],
	max_candidates: int = 5,
) -> list[dict[str, Any]]:
	candidates: list[dict[str, Any]] = []
	generated_candidates = generate_candidates(
		decision_input=decision_input,
		bias_context=bias_context,
		retrieved_documents=retrieved_documents,
		max_candidates=max_candidates,
	)
	for candidate in generated_candidates:
		if _validate_candidate(candidate):
			candidates.append(_normalize_candidate(candidate, retrieved_documents))
		else:
			candidates.append(_normalize_candidate(candidate, retrieved_documents))
	if ENABLE_GRC_CANDIDATE:
		try:
			raw = generate_grc(
				decision_input=decision_input,
				retrieved_documents=retrieved_documents,
				bias_context=bias_context,
			)
			grc_text = _clean_output(raw)
			candidates.append(
				_normalize_candidate(
					{
					"text": grc_text,
					"claims": [part.strip() for part in re.split(r"(?<=[.!?])\s+", grc_text) if part.strip()],
					"evidence": [str(document.get("content", "")).strip() for document in retrieved_documents[:2] if str(document.get("content", "")).strip()],
					"assumptions": ["GRC output is treated as a single structured candidate."],
					"limitations": ["GRC may compress multiple reasoning steps into one pass."],
					"issues": [],
					"confidence": 0.8,
					"supported_claims": [],
					"unsupported_claims": [],
					"source": "grc",
					},
					retrieved_documents,
				)
			)
		except Exception:
			pass

	for cautious in (False, True):
		candidate_text = _deterministic_candidate(
			retrieved_documents=retrieved_documents,
			bias_context=bias_context,
			cautious=cautious,
			decision_input=decision_input,
		)
		candidates.append(
			_normalize_candidate(
				{
				"text": candidate_text,
				"claims": [part.strip() for part in re.split(r"(?<=[.!?])\s+", candidate_text) if part.strip()],
				"evidence": [str(document.get("content", "")).strip() for document in retrieved_documents[:2] if str(document.get("content", "")).strip()],
				"assumptions": ["Deterministic synthesis relies on the retrieved evidence and bias summary."],
				"limitations": ["This candidate is generated without an additional LLM pass."],
				"issues": [],
				"confidence": 0.40 if not cautious else 0.35,
				"supported_claims": [],
				"unsupported_claims": [],
				"source": "deterministic_cautious" if cautious else "deterministic",
				},
				retrieved_documents,
			)
		)

	deduped: list[dict[str, Any]] = []
	seen_texts: set[str] = set()
	for candidate in candidates:
		text = str(candidate.get("text", "")).strip()
		if not text or text in seen_texts or text == "INSUFFICIENT_CONTEXT":
			continue
		seen_texts.add(text)
		deduped.append(candidate)

	# Remove deterministic candidates entirely when LLM candidates exist
	llm_candidates = [c for c in deduped if not str(c.get("source", "")).startswith("deterministic")]
	if llm_candidates:
		deduped = llm_candidates

	return deduped[:max_candidates]


def run(
	decision_input: str,
	bias_summary: dict[str, Any],
	base_k: int = 3,
	retry_k: int = 6,
	max_candidates: int = 2,
) -> dict[str, Any]:
	"""Run the additive bias -> retrieval -> agents -> guard -> control pipeline."""
	reset_llm_trace()
	trace = _trace_template(base_k)
	warnings: list[str] = []
	current_k = base_k
	round_number = 1
	run_started = time.monotonic()

	if not _has_valid_numbers(bias_summary):
		trace["thinkbrake"] = _trace_thinkbrake("reject", "insufficient_bias_summary", 0)
		return _rejection_result(
			bias_summary,
			["Insufficient numeric evidence to assess bias"],
			trace,
		)

	bias_context = _build_bias_context(bias_summary)
	trace["bias"] = dict(bias_context)

	while round_number <= MAX_ROUNDS:
		trace["rounds"] = round_number
		retrieval_result = retrieve(decision_input, top_k=current_k, retry_k=retry_k)
		retrieved_documents = list(retrieval_result.get("documents", []))
		trace["rag"] = {
			"used_k": int(retrieval_result.get("used_k", current_k)),
			"retried": bool(retrieval_result.get("retried", False)),
			"is_sufficient": bool(retrieval_result.get("is_sufficient", False)),
			"coverage": dict(retrieval_result.get("coverage", {})),
			"documents": _trace_documents(retrieved_documents),
		}

		if not retrieval_result["is_sufficient"]:
			warnings.append("INSUFFICIENT_CONTEXT")
			trace["thinkbrake"] = _trace_thinkbrake("reject", "insufficient_context", round_number)
			return {
				"explanation": f'Insufficient grounded evidence to produce a reliable explanation for: "{decision_input}". Please refine your query or try a different topic.',
				"confidence": 0.0,
				"bias_detected": False,
				"evidence_used": [{"content": str(d.get("content", ""))} for d in retrieved_documents[:2]],
				"warnings": warnings,
				"trace": trace,
				"mode": "rejected",
			}

		supporting_documents = _supporting_documents(retrieved_documents, bias_context)
		candidates = _grc_consensus(
			decision_input=decision_input,
			retrieved_documents=retrieved_documents,
			bias_context=bias_context,
			max_candidates=max_candidates,
		)
		candidate_limit = max(1, MAX_REVIEW_CANDIDATES)
		candidates_to_review = candidates[:candidate_limit]
		if len(candidates) > len(candidates_to_review):
			warnings.append(
				f"Reviewed top {len(candidates_to_review)} of {len(candidates)} candidates to meet latency budget."
			)

		scored_candidates: list[dict[str, Any]] = []
		for candidate in candidates_to_review:
			candidate = _normalize_candidate(candidate, retrieved_documents)
			if not _validate_candidate(candidate):
				continue
			candidate_text = str(candidate.get("text", "")).strip()
			if not candidate_text or candidate_text == "INSUFFICIENT_CONTEXT":
				continue

			evidence_review = review_evidence(candidate_text, supporting_documents)
			candidate_warnings: list[str] = []
			if not evidence_review.get("is_grounded", False):
				evidence_review = dict(evidence_review)
				evidence_review["confidence"] = max(0.0, float(evidence_review.get("confidence", 0.0)) - 0.3)
				evidence_review["issues"] = [
					*list(evidence_review.get("issues", [])),
					"Weak evidence grounding.",
				]
				candidate_warnings.append("Weak evidence grounding")

			grounded_candidate = _ground_candidate(candidate, evidence_review, retrieved_documents)
			if grounded_candidate is None:
				candidate_warnings.append("Candidate discarded because no claims were sufficiently grounded.")
				continue
			trimmed_weak = int(dict(grounded_candidate.get("grounding_status", {})).get("weak_claims_trimmed", 0))
			if trimmed_weak > 0:
				candidate_warnings.append(
					f"Weak-claim control trimmed {trimmed_weak} weak claims to keep grounded reasoning focused."
				)
			if len(grounded_candidate.get("unsupported_claims", [])) > 0:
				candidate_warnings.append("Unsupported claims removed before synthesis.")
			candidate = grounded_candidate
			candidate_text = str(candidate.get("text", "")).strip()

			critic_review = review_critique(candidate_text, retrieved_documents)
			fairness_review = review_fairness(candidate_text, retrieved_documents, bias_summary)
			score = _candidate_score(
				candidate=candidate,
				candidate_text=candidate_text,
				evidence_review=evidence_review,
				critic_review=critic_review,
				fairness_review=fairness_review,
				bias_summary=bias_summary,
				bias_context=bias_context,
			)
			score_breakdown = _score_breakdown(
				candidate=candidate,
				candidate_text=candidate_text,
				evidence_review=evidence_review,
				critic_review=critic_review,
				fairness_review=fairness_review,
				bias_context=bias_context,
			)
			candidate_id = len(scored_candidates) + 1
			scored_candidates.append(
				{
					"candidate_id": candidate_id,
					"candidate": candidate,
					"evidence_review": evidence_review,
					"critic_review": critic_review,
					"fairness_review": fairness_review,
					"score": score,
					"score_breakdown": score_breakdown,
					"confidence": score,
					"warnings": candidate_warnings,
				}
			)

		if not scored_candidates:
			fallback_text = _deterministic_candidate(
				retrieved_documents=retrieved_documents,
				bias_context=bias_context,
				cautious=True,
				decision_input=decision_input,
			)
			scored_candidates.append(
				{
					"candidate_id": 1,
					"candidate": {
						"text": fallback_text,
						"claims": [part.strip() for part in re.split(r"(?<=[.!?])\s+", fallback_text) if part.strip()],
						"evidence": [str(document.get("content", "")).strip() for document in retrieved_documents[:2] if str(document.get("content", "")).strip()],
						"assumptions": ["Fallback uses only the retrieved context and bias summary."],
						"limitations": ["Used because no candidate survived scoring."],
					},
					"evidence_review": {
						"text": "Fallback candidate selected because no candidates were scored.",
						"issues": [],
						"confidence": 0.5,
						"supported_claims": [],
						"unsupported_claims": [],
						"is_grounded": bool(retrieved_documents),
					},
					"critic_review": {
						"text": "Fallback candidate selected because no candidates were scored.",
						"issues": [],
						"confidence": 0.5,
						"supported_claims": [],
						"unsupported_claims": [],
					},
					"fairness_review": {
						"text": "Fallback candidate selected because no candidates were scored.",
						"issues": [],
						"confidence": 0.5,
						"supported_claims": [],
						"unsupported_claims": [],
					},
					"score": 0.35,
					"score_breakdown": {
						"base": 0.35,
						"penalty": 0.0,
						"structure_bonus": 0.0,
						"depth_reward": 0.0,
						"chain_reward": 0.0,
						"agreement_bonus": 0.0,
						"bias_boost": 0.0,
						"raw_score": 0.35,
						"depth_score": 0.0,
					},
					"confidence": 0.35,
					"warnings": ["No scored candidates; used deterministic fallback candidate."],
				}
			)
			warnings.append("No scored candidates; used deterministic fallback candidate.")

		reject_votes = sum(1 for candidate in scored_candidates if float(candidate["confidence"]) < 0.3)
		trace["roundtable"] = _trace_roundtable(scored_candidates, reject_votes=reject_votes)
		if reject_votes >= 2:
			warnings.append("Consensus rejected the explanation candidates.")
			trace["thinkbrake"] = _trace_thinkbrake("reject", "consensus_reject_votes", round_number)
			return _rejection_result(
				bias_summary,
				warnings,
				trace,
				retrieved_documents=retrieved_documents,
				bias_context=bias_context,
			)

		scored_candidates.sort(key=lambda item: item["score"], reverse=True)
		print(
			"[DEBUG] scores="
			+ ", ".join(
				f"id={item.get('candidate_id')}:{float(item.get('score', 0.0)):.3f}"
				for item in scored_candidates
			)
		)
		synthesis = _synthesize_candidates(scored_candidates, retrieved_documents, bias_context, decision_input=decision_input)
		selected = scored_candidates[0]
		trace["roundtable"] = _trace_roundtable(
			scored_candidates,
			selected_candidate_id=int(selected.get("candidate_id", 1)),
			reject_votes=reject_votes,
		)
		print(f"[DEBUG] round={round_number}, candidates={len(scored_candidates)}")
		selected_warnings = list(selected.get("warnings", []))
		final_text = _normalize_terms(
			_clean_output(str(synthesis.get("text", selected["candidate"]["text"]))),
			str(bias_context.get("metric_type", "")),
		)
		trace["synthesis"] = {
			"source_candidate_ids": [int(item.get("candidate_id", 0)) for item in scored_candidates[: min(3, len(scored_candidates))]],
			"claims": [str(claim) for claim in synthesis.get("claims", [])],
			"evidence": [str(item) for item in synthesis.get("evidence", [])],
			"assumptions": [str(item) for item in synthesis.get("assumptions", [])],
			"limitations": [str(item) for item in synthesis.get("limitations", [])],
			"conflicts": [str(item) for item in synthesis.get("conflicts", [])],
			"contrast_pairs": [dict(item) for item in synthesis.get("contrast_pairs", [])],
			"claim_graph": dict(synthesis.get("claim_graph", {})),
			"claim_evidence_links": [dict(link) for link in selected.get("candidate", {}).get("claim_evidence_links", [])],
			"claim_bindings": [dict(binding) for binding in selected.get("candidate", {}).get("claim_bindings", [])],
			"grounding_status": dict(selected.get("candidate", {}).get("grounding_status", {})),
			"source_trust_score": float(selected.get("candidate", {}).get("source_trust_score", 0.0)),
			"cluster_count": int(synthesis.get("cluster_count", 0)),
			"resolution_notes": [str(item) for item in synthesis.get("resolution_notes", [])],
			"confidence": round(float(synthesis.get("confidence", 0.0)), 2),
		}
		if len(trace["synthesis"]["claims"]) == 0:
			warnings.append("Insufficient grounded evidence: all candidate claims were filtered out.")
			trace["thinkbrake"] = _trace_thinkbrake("reject", "no_grounded_claims", round_number)
			return _rejection_result(
				bias_summary,
				warnings,
				trace,
				retrieved_documents=retrieved_documents,
				bias_context=bias_context,
			)

		guard_result = verify(
			explanation=final_text,
			retrieved_documents=supporting_documents,
		)
		trace["halluguard"] = _trace_halluguard(guard_result)
		print(f"[DEBUG] guard_conf={guard_result['confidence']}")
		if guard_result["confidence"] < 0.3:
			if guard_result.get("warning"):
				warnings.append(str(guard_result["warning"]))
			warnings.extend(selected_warnings)
			warnings.append("Rejected: HalluGuard confidence below 0.3.")
			trace["thinkbrake"] = _trace_thinkbrake("reject", "halluguard_below_minimum", round_number)
			return _rejection_result(
				bias_summary,
				warnings,
				trace,
				retrieved_documents=retrieved_documents,
				bias_context=bias_context,
			)
		if guard_result["confidence"] < 0.5:
			selected_warnings.append("Weak grounding detected")

		confidence_components = _confidence_components(
			selected=selected,
			synthesis=synthesis,
			guard_result=guard_result,
			reject_votes=reject_votes,
			candidate_count=len(scored_candidates),
		)
		final_confidence = float(confidence_components["final"])
		trace["confidence_breakdown"] = dict(confidence_components)
		if confidence_components["coverage"] < 0.55:
			warnings.append("Strict grounding penalty: insufficient claim-to-evidence coverage.")
		if confidence_components["source_trust"] < 0.7:
			warnings.append("Strict grounding penalty: evidence source trust is low.")

		# Early exit: confidence is already good enough — skip further rounds
		if final_confidence >= 0.5 and confidence_components["coverage"] >= 0.5 and confidence_components["grounding"] >= 0.4:
			trace["thinkbrake"] = _trace_thinkbrake("accept", "early_exit_high_confidence", round_number)
			return _acceptance_result(
				explanation=final_text,
				final_confidence=final_confidence,
				bias_summary=bias_summary,
				retrieved_documents=retrieved_documents,
				bias_context=bias_context,
				warnings=warnings,
				trace=trace,
			)

		elapsed_seconds = time.monotonic() - run_started
		if final_confidence < REFINEMENT_ACCEPT_THRESHOLD or elapsed_seconds > REFINEMENT_TIMEOUT_SECONDS:
			warnings.append("Returning best partial candidate after bounded refinement/timeout.")
			trace["thinkbrake"] = _trace_thinkbrake("accept", "bounded_refinement_limit", round_number)
			return _acceptance_result(
				explanation=final_text,
				final_confidence=final_confidence,
				bias_summary=bias_summary,
				retrieved_documents=retrieved_documents,
				bias_context=bias_context,
				warnings=warnings,
				trace=trace,
			)
		decision = decide(final_confidence, round_number)
		
		if elapsed_seconds > GLOBAL_PIPELINE_TIMEOUT_SECONDS:
			warnings.append("Global pipeline timeout exceeded, returning best partial result.")
			trace["thinkbrake"] = _trace_thinkbrake("accept", "global_timeout_exceeded", round_number)
			return _acceptance_result(
				explanation=final_text,
				final_confidence=final_confidence,
				bias_summary=bias_summary,
				retrieved_documents=retrieved_documents,
				bias_context=bias_context,
				warnings=warnings,
				trace=trace,
			)

		trace["thinkbrake"] = _trace_thinkbrake(
			str(decision.get("action", "reject")),
			str(decision.get("reason", "unknown")),
			round_number,
		)

		if decision["action"] == "accept":
			warnings.extend(selected_warnings)
			return _acceptance_result(
				explanation=final_text,
				final_confidence=final_confidence,
				bias_summary=bias_summary,
				retrieved_documents=retrieved_documents,
				bias_context=bias_context,
				warnings=warnings,
				trace=trace,
			)

		if decision["action"] == "reject":
			warnings.extend(selected_warnings)
			return _rejection_result(
				bias_summary=bias_summary,
				warnings=warnings,
				trace=trace,
				retrieved_documents=retrieved_documents,
				bias_context=bias_context,
			)

		if guard_result.get("warning"):
			warnings.append(str(guard_result["warning"]))
		warnings.extend(selected_warnings)
		warnings.append("Bounded refinement exhausted; returning best partial candidate.")
		return _acceptance_result(
			explanation=final_text,
			final_confidence=final_confidence,
			bias_summary=bias_summary,
			retrieved_documents=retrieved_documents,
			bias_context=bias_context,
			warnings=warnings,
			trace=trace,
		)

	warnings.append("Maximum rounds reached.")
	trace["thinkbrake"] = _trace_thinkbrake("reject", "max_rounds_reached", MAX_ROUNDS)
	return _rejection_result(
		bias_summary,
		warnings,
		trace,
		retrieved_documents=[],
		bias_context=bias_context,
	)
