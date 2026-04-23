"""RAG retrieval service with type-aware filtering."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def _tokenize(text: str) -> set[str]:
	return set(re.findall(r"[a-z]+", text.lower()))


def _score(query_tokens: set[str], content: str) -> int:
	return len(query_tokens & _tokenize(content))


def _bucket_name(record: dict[str, Any]) -> str:
	if record.get("type") == "definition":
		return "definition"
	if record.get("type") == "rule":
		return "rule"
	if record.get("type") == "interpretation":
		return "interpretation"
	if record.get("type") == "failure_mode":
		return "failure_mode"
	return "other"


def load_knowledge_base(path: str | Path | None = None) -> list[dict[str, Any]]:
	"""Load knowledge entries from JSONL."""
	if path is None:
		repo_root = Path(__file__).resolve().parents[2]
		path = repo_root / "data" / "knowledge_base" / "knowledge_base.jsonl"

	records: list[dict[str, Any]] = []
	with Path(path).open("r", encoding="utf-8") as file_handle:
		for line in file_handle:
			line = line.strip()
			if line:
				records.append(json.loads(line))
	return records


def retrieve_with_type_filter(
	query: str,
	records: list[dict[str, Any]],
	top_k: int = 8,
	required_buckets: tuple[str, ...] = ("definition", "rule", "interpretation"),
	optional_buckets: tuple[str, ...] = ("failure_mode",),
) -> dict[str, Any]:
	"""Retrieve top-k entries while enforcing required reasoning types."""
	query_tokens = _tokenize(query)
	scored = []
	for record in records:
		content = str(record.get("content", ""))
		score = _score(query_tokens, content)
		if score > 0:
			scored.append((score, record))

	scored.sort(key=lambda item: (-item[0], item[1].get("type", ""), item[1].get("category", "")))

	selected: list[dict[str, Any]] = []
	used_ids: set[str] = set()

	for bucket in required_buckets:
		for _, record in scored:
			record_id = str(record.get("id", ""))
			if record_id in used_ids:
				continue
			if _bucket_name(record) == bucket:
				selected.append(record)
				used_ids.add(record_id)
				break
		else:
			for record in records:
				record_id = str(record.get("id", ""))
				if record_id in used_ids:
					continue
				if _bucket_name(record) == bucket:
					selected.append(record)
					used_ids.add(record_id)
					break

	for bucket in optional_buckets:
		for _, record in scored:
			record_id = str(record.get("id", ""))
			if record_id in used_ids:
				continue
			if _bucket_name(record) == bucket:
				selected.append(record)
				used_ids.add(record_id)
				break

	for _, record in scored:
		if len(selected) >= top_k:
			break
		record_id = str(record.get("id", ""))
		if record_id in used_ids:
			continue
		selected.append(record)
		used_ids.add(record_id)

	coverage = {
		bucket: any(_bucket_name(record) == bucket for record in selected)
		for bucket in required_buckets + optional_buckets
	}

	return {
		"query": query,
		"top_k": top_k,
		"required_buckets": list(required_buckets),
		"optional_buckets": list(optional_buckets),
		"coverage": coverage,
		"documents": selected,
	}
