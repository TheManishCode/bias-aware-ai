"""Wrapper around the existing lexical retrieval service."""

from __future__ import annotations

from typing import Any

from backend.services.rag import load_knowledge_base, retrieve_with_type_filter


_RECORDS: list[dict[str, Any]] | None = None
_CACHE: dict[tuple[str, int], dict[str, Any]] = {}
_TYPE_PRIORITY = {
	"interpretation": 3,
	"rule": 2,
	"failure_mode": 2,
	"definition": 1,
}


def _records() -> list[dict[str, Any]]:
	global _RECORDS
	if _RECORDS is None:
		_RECORDS = load_knowledge_base()
	return _RECORDS


def _retrieve_once(query: str, top_k: int) -> dict[str, Any]:
	cache_key = (query, top_k)
	if cache_key not in _CACHE:
		# LRU cap — evict oldest entry if cache grows too large
		if len(_CACHE) > 128:
			_CACHE.pop(next(iter(_CACHE)))
		_CACHE[cache_key] = retrieve_with_type_filter(query, _records(), top_k=top_k)
	return _CACHE[cache_key]


def _is_sufficient(result: dict[str, Any]) -> bool:
	documents = result.get("documents", [])
	coverage = result.get("coverage", {})
	required = ("definition", "rule", "interpretation")
	if not documents:
		return False
	if not all(bool(coverage.get(bucket)) for bucket in required):
		return False
	if len(documents) < 3:
		return False
	return True


def _prioritize_documents(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
	return sorted(
		documents,
		key=lambda document: _TYPE_PRIORITY.get(str(document.get("type", "")), 0),
		reverse=True,
	)


def retrieve(query: str, top_k: int = 3, retry_k: int = 6) -> dict[str, Any]:
	"""Retrieve context and retry once before agents if quality is too low."""
	# Enrich query with bias-related terms for better semantic coverage
	enriched_query = f"{query} fairness bias discrimination demographic parity"
	first = _retrieve_once(enriched_query, top_k)
	if _is_sufficient(first):
		return {
			"documents": _prioritize_documents(list(first.get("documents", []))),
			"coverage": dict(first.get("coverage", {})),
			"used_k": top_k,
			"retried": False,
			"is_sufficient": True,
		}

	second = _retrieve_once(enriched_query, retry_k)
	return {
		"documents": _prioritize_documents(list(second.get("documents", []))),
		"coverage": dict(second.get("coverage", {})),
		"used_k": retry_k,
		"retried": True,
		"is_sufficient": _is_sufficient(second),
	}
