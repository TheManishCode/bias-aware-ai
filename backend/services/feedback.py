"""Simple feedback store for claim-level accept/reject signals.

Persists rejected and accepted claims to a JSON file so the scoring function
can penalize claims that users have previously flagged as incorrect, and
boost claims that were accepted.

Uses fuzzy matching (difflib) so slight wording variations still match.
"""

from __future__ import annotations

import difflib
import json
import os
import threading
from pathlib import Path
from typing import Any


_FEEDBACK_PATH = Path(os.getenv(
	"FEEDBACK_STORE_PATH",
	str(Path(__file__).resolve().parents[2] / "data" / "feedback.json"),
))
_lock = threading.Lock()
_rejected_claims: set[str] | None = None
_accepted_claims: set[str] | None = None

FUZZY_THRESHOLD = 0.8


def _normalize_claim(claim: str) -> str:
	return claim.lower().strip()[:80]


def _load() -> tuple[set[str], set[str]]:
	global _rejected_claims, _accepted_claims
	if _rejected_claims is not None and _accepted_claims is not None:
		return _rejected_claims, _accepted_claims
	try:
		raw = json.loads(_FEEDBACK_PATH.read_text(encoding="utf-8"))
		_rejected_claims = {_normalize_claim(c) for c in raw.get("rejected_claims", [])}
		_accepted_claims = {_normalize_claim(c) for c in raw.get("accepted_claims", [])}
	except (FileNotFoundError, json.JSONDecodeError):
		_rejected_claims = set()
		_accepted_claims = set()
	return _rejected_claims, _accepted_claims


def _save() -> None:
	_FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
	payload = {
		"rejected_claims": sorted(_rejected_claims or set()),
		"accepted_claims": sorted(_accepted_claims or set()),
	}
	_FEEDBACK_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _fuzzy_match(claim: str, stored_claims: set[str]) -> bool:
	"""Check if claim fuzzy-matches any stored claim."""
	norm = _normalize_claim(claim)
	for stored in stored_claims:
		if difflib.SequenceMatcher(None, norm, stored).ratio() > FUZZY_THRESHOLD:
			return True
	return False


def get_rejected_claims() -> set[str]:
	"""Return the set of normalized rejected claim strings."""
	with _lock:
		return set(_load()[0])


def get_accepted_claims() -> set[str]:
	"""Return the set of normalized accepted claim strings."""
	with _lock:
		return set(_load()[1])


def record_feedback(claim: str, accepted: bool) -> None:
	"""Record user feedback for a claim."""
	normalized = _normalize_claim(claim)
	if not normalized:
		return
	with _lock:
		rej, acc = _load()
		if accepted:
			rej.discard(normalized)
			acc.add(normalized)
		else:
			acc.discard(normalized)
			rej.add(normalized)
		_save()


def feedback_adjustment(claims: list[str]) -> float:
	"""Return net adjustment (bonus is positive, penalty is negative).
	
	Uses fuzzy matching so slight wording variations still apply feedback.
	Applies decay when feedback store grows large to prevent permanent lock-in.
	"""
	rejected = get_rejected_claims()
	accepted = get_accepted_claims()

	# Apply a simple decay if the feedback store grows very large to prevent permanent lock-in
	total_feedback = len(rejected) + len(accepted)
	decay = max(0.5, 1.0 - (total_feedback / 200.0))

	adj = 0.0
	if rejected:
		rejection_count = sum(1 for claim in claims if _fuzzy_match(claim, rejected))
		adj -= min(0.3, 0.1 * rejection_count) * decay
	if accepted:
		accept_count = sum(1 for claim in claims if _fuzzy_match(claim, accepted))
		adj += min(0.15, 0.05 * accept_count) * decay
	return adj


def get_feedback_summary() -> dict[str, Any]:
	"""Return summary for debugging/audit."""
	rejected = get_rejected_claims()
	accepted = get_accepted_claims()
	return {
		"total_rejected_claims": len(rejected),
		"total_accepted_claims": len(accepted),
		"store_path": str(_FEEDBACK_PATH),
	}
