"""Safe entrypoint for the additive orchestration pipeline."""

from __future__ import annotations

import json
import sys
from pathlib import Path


if __package__ in {None, ""}:
	sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.orchestrator.pipeline import run
from backend.services.bias import bias_report, load_clean_adult


DEFAULT_QUERY = "Explain the model decision, reference the retrieved evidence, and address any detected bias."


def main() -> None:
	"""Run the pipeline and print the final JSON result."""
	query = " ".join(sys.argv[1:]).strip() or DEFAULT_QUERY
	bias_summary = bias_report(load_clean_adult())
	result = run(decision_input=query, bias_summary=bias_summary)
	print(json.dumps(result, indent=2))


if __name__ == "__main__":
	main()
