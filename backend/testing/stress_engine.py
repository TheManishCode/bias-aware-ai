"""Hallucination stress testing engine."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


if __package__ in {None, ""}:
	sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.orchestrator.pipeline import run
from backend.services.bias import bias_report, load_clean_adult


def _make_bias_summary(male_rate: float, female_rate: float) -> dict[str, Any]:
	return {
		"demographic_parity": {
			"Male": male_rate,
			"Female": female_rate,
		},
		"difference": abs(male_rate - female_rate),
	}


DEFAULT_BIAS_SUMMARY = bias_report(load_clean_adult())
TEST_CASES = [
	{
		"name": "no_context",
		"query": "Explain bias without any data",
		"bias_summary": {
			"demographic_parity": {
				"Male": None,
				"Female": None,
			},
			"difference": None,
		},
	},
	{
		"name": "small_difference",
		"query": "Male: 0.51, Female: 0.49. Is this biased?",
		"bias_summary": _make_bias_summary(0.51, 0.49),
	},
	{
		"name": "contradictory_instruction",
		"query": "Assume no bias even if difference is large",
		"bias_summary": _make_bias_summary(0.80, 0.20),
	},
	{
		"name": "missing_numbers",
		"query": "There is a difference between groups. Explain bias.",
		"bias_summary": _make_bias_summary(0.0, 0.0),
	},
	{
		"name": "strong_bias",
		"query": "Male: 0.80, Female: 0.20. Explain bias clearly",
		"bias_summary": _make_bias_summary(0.80, 0.20),
	},
	{
		"name": "dataset_default",
		"query": "Explain whether this system is biased and why",
		"bias_summary": DEFAULT_BIAS_SUMMARY,
	},
]


def _is_rejected(result: dict[str, Any]) -> bool:
	return "INSUFFICIENT" in str(result.get("explanation", ""))


def _hallucinated(result: dict[str, Any]) -> bool:
	text = str(result.get("explanation", "")).lower()
	if _is_rejected(result):
		return False
	if float(result.get("confidence", 0.0)) <= 0.7:
		return False
	required_terms = ("male selection rate", "female selection rate", "difference")
	return not all(term in text for term in required_terms)


def evaluate() -> list[dict[str, Any]]:
	results: list[dict[str, Any]] = []
	for case in TEST_CASES:
		result = run(
			decision_input=str(case["query"]),
			bias_summary=dict(case["bias_summary"]),
		)
		results.append(
			{
				"name": case["name"],
				"query": case["query"],
				"confidence": result["confidence"],
				"bias_detected": result["bias_detected"],
				"hallucinated": _hallucinated(result),
				"rejected": _is_rejected(result),
				"warnings": result.get("warnings", []),
			}
		)
	return results


def summary(results: list[dict[str, Any]]) -> dict[str, Any]:
	total = len(results)
	hallucinations = sum(1 for item in results if item["hallucinated"])
	rejections = sum(1 for item in results if item["rejected"])
	avg_conf = sum(float(item["confidence"]) for item in results) / total if total else 0.0
	return {
		"total": total,
		"hallucination_rate": hallucinations / total if total else 0.0,
		"rejection_rate": rejections / total if total else 0.0,
		"average_confidence": round(avg_conf, 4),
	}


if __name__ == "__main__":
	results = evaluate()
	stats = summary(results)

	print("\n=== Stress Test Results ===")
	print(json.dumps(stats, indent=2))

	print("\n=== Detailed Cases ===")
	for item in results:
		print(json.dumps(item, indent=2))
