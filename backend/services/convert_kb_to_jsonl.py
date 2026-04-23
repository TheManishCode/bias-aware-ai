"""Convert knowledge base text files into a single JSONL dataset."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4


TYPE_MAP: dict[str, str] = {
	"fairness_definitions": "definition",
	"bias_rules": "rule",
	"bias_examples": "example",
	"interpretations": "interpretation",
	"statistical_interpretations": "interpretation",
	"failure_modes": "failure_mode",
	"hallucination": "pattern",
	"ethics_principles": "principle",
	"mitigation_strategies": "strategy",
	"tradeoffs": "tradeoff",
	"legal_framework": "policy",
}


CATEGORY_MAP: dict[str, str] = {
	"fairness_definitions": "fairness",
	"bias_rules": "bias",
	"bias_examples": "bias",
	"interpretations": "bias",
	"statistical_interpretations": "statistics",
	"failure_modes": "failure",
	"hallucination": "hallucination",
	"ethics_principles": "ethics",
	"mitigation_strategies": "mitigation",
	"tradeoffs": "tradeoff",
	"legal_framework": "legal",
}


def iter_knowledge_lines(knowledge_dir: Path) -> list[dict[str, str | float]]:
	"""Read bullet-style lines from each .txt file and emit structured records."""
	records: list[dict[str, str | float]] = []

	for txt_path in sorted(knowledge_dir.glob("*.txt")):
		stem = txt_path.stem
		entry_type = TYPE_MAP.get(stem, "knowledge")
		category = CATEGORY_MAP.get(stem, stem)
		with txt_path.open("r", encoding="utf-8") as file_handle:
			for raw_line in file_handle:
				line = raw_line.strip()
				if not line:
					continue
				if line.startswith("- "):
					line = line[2:].strip()
				records.append(
					{
						"id": str(uuid4()),
						"type": entry_type,
						"category": category,
						"content": line,
						"source": txt_path.name,
						"weight": 1.0,
					}
				)

	return records


def main() -> None:
	repo_root = Path(__file__).resolve().parents[2]
	knowledge_dir = repo_root / "data" / "knowledge_base"
	output_path = knowledge_dir / "knowledge_base.jsonl"

	records = iter_knowledge_lines(knowledge_dir)

	with output_path.open("w", encoding="utf-8") as output_file:
		for record in records:
			output_file.write(json.dumps(record, ensure_ascii=False) + "\n")

	print(f"Wrote {len(records)} entries to {output_path}")


if __name__ == "__main__":
	main()
