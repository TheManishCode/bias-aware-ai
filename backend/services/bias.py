"""Bias detection service."""

from pathlib import Path
from typing import Any

import pandas as pd


def load_clean_adult(path: str | Path | None = None) -> pd.DataFrame:
	"""Load the cleaned Adult dataset.

	Defaults to data/clean_adult.csv at repository root.
	"""
	if path is None:
		repo_root = Path(__file__).resolve().parents[2]
		path = repo_root / "data" / "clean_adult.csv"
	return pd.read_csv(path)


def _target_to_binary(series: pd.Series) -> pd.Series:
	"""Map income labels to binary outcomes where >50K is 1."""
	return series.astype(str).apply(lambda x: 1 if ">50K" in x else 0)


def demographic_parity(
	df: pd.DataFrame,
	sensitive_attr: str = "sex",
	target: str = "income",
) -> dict[str, float]:
	"""Compute positive outcome rate P(Y=1 | A=g) per sensitive group."""
	if sensitive_attr not in df.columns:
		raise ValueError(f"Missing sensitive attribute column: {sensitive_attr}")
	if target not in df.columns:
		raise ValueError(f"Missing target column: {target}")

	df_copy = df.copy()
	working = df_copy[[sensitive_attr, target]].copy()
	working[target] = _target_to_binary(working[target])

	groups = working[sensitive_attr].dropna().unique()
	results: dict[str, float] = {}
	for group in groups:
		subset = working[working[sensitive_attr] == group]
		results[str(group)] = float(subset[target].mean())

	return results


def counterfactual_check(df: pd.DataFrame, row_index: int) -> dict[str, str]:
	"""Simple counterfactual: flip sex value for one row."""
	if "sex" not in df.columns:
		raise ValueError("Missing required column: sex")

	row = df.iloc[row_index].copy()
	original = str(row["sex"])
	flipped = "Female" if original == "Male" else "Male"

	row_flipped = row.copy()
	row_flipped["sex"] = flipped

	return {"original": original, "flipped": flipped}


def bias_report(
	df: pd.DataFrame,
	sensitive_attr: str = "sex",
	target: str = "income",
) -> dict[str, Any]:
	"""Create a bias summary report from demographic parity."""
	dp = demographic_parity(df, sensitive_attr=sensitive_attr, target=target)

	if "Male" in dp and "Female" in dp:
		difference = abs(dp["Male"] - dp["Female"])
	elif len(dp) >= 2:
		values = list(dp.values())
		difference = abs(max(values) - min(values))
	elif len(dp) == 1:
		difference = 0.0
	else:
		difference = 0.0

	return {"demographic_parity": dp, "difference": float(difference)}


def main() -> None:
	"""Run a local bias check on the cleaned Adult dataset."""
	df = load_clean_adult()
	print(bias_report(df))


if __name__ == "__main__":
	main()
