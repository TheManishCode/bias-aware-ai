"""Lightweight AIF360-compatible fairness metrics.

Computes industry-standard bias metrics from the Adult dataset CSV
without requiring the full IBM AIF360 dependency.  Results are cached
after first computation.
"""

from __future__ import annotations

import csv
import math
import os
from pathlib import Path
from typing import Any


_CACHE: dict[str, Any] | None = None
_DATASET_PATH = os.getenv(
	"ADULT_DATASET_PATH",
	str(Path(__file__).resolve().parents[2] / "data" / "clean_adult.csv"),
)


def _load_dataset() -> list[dict[str, str]]:
	with open(_DATASET_PATH, newline="", encoding="utf-8") as fh:
		return list(csv.DictReader(fh))


def _compute_metrics() -> dict[str, Any]:
	rows = _load_dataset()
	total = len(rows)
	if total == 0:
		return {"error": "Dataset is empty", "total_samples": 0}

	# --- Group counts ---
	male_total = male_positive = 0
	female_total = female_positive = 0

	for row in rows:
		sex = row.get("sex", "").strip()
		income = row.get("income", "").strip()
		is_positive = income == ">50K"

		if sex == "Male":
			male_total += 1
			if is_positive:
				male_positive += 1
		elif sex == "Female":
			female_total += 1
			if is_positive:
				female_positive += 1

	male_rate = male_positive / male_total if male_total else 0.0
	female_rate = female_positive / female_total if female_total else 0.0

	# --- AIF360-compatible metrics ---

	# 1. Disparate Impact (should be ≥0.8 for fairness)
	disparate_impact = female_rate / male_rate if male_rate > 0 else 0.0

	# 2. Statistical Parity Difference (should be close to 0)
	statistical_parity_diff = female_rate - male_rate

	# 3. Theil Index (generalized entropy, measures inequality)
	overall_rate = (male_positive + female_positive) / total if total > 0 else 0.0
	theil_index = 0.0
	if overall_rate > 0:
		for row in rows:
			income = row.get("income", "").strip()
			y = 1.0 if income == ">50K" else 0.0
			if y > 0:
				ratio = y / overall_rate
				theil_index += ratio * math.log(ratio)
		theil_index /= total

	# 4. Four-fifths (80%) rule
	four_fifths_pass = disparate_impact >= 0.8

	return {
		"dataset": "UCI Adult Census (clean_adult.csv)",
		"total_samples": total,
		"privileged_group": {"attribute": "sex", "value": "Male", "count": male_total},
		"unprivileged_group": {"attribute": "sex", "value": "Female", "count": female_total},
		"privileged_positive_rate": round(male_rate, 4),
		"unprivileged_positive_rate": round(female_rate, 4),
		"metrics": {
			"disparate_impact": round(disparate_impact, 4),
			"statistical_parity_difference": round(statistical_parity_diff, 4),
			"theil_index": round(theil_index, 4),
			"four_fifths_rule_pass": four_fifths_pass,
		},
		"interpretation": (
			"The dataset shows significant gender disparity in positive outcomes."
			if not four_fifths_pass
			else "The dataset passes the four-fifths rule for gender parity."
		),
		"methodology": "AIF360-compatible (disparate impact, statistical parity, Theil index)",
		"framework_reference": "IBM AI Fairness 360 — https://aif360.mybluemix.net/",
	}


def compute() -> dict[str, Any]:
	"""Return cached AIF360-compatible metrics."""
	global _CACHE
	if _CACHE is None:
		_CACHE = _compute_metrics()
	return _CACHE
