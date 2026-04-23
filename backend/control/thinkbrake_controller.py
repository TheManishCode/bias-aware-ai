"""Strict control policy for retry and rejection decisions."""

from __future__ import annotations


HIGH_CONF = 0.75
LOW_CONF = 0.50
MAX_ROUNDS = 1


def decide(confidence: float, round_number: int) -> dict[str, str]:
	"""Choose whether to accept, retry, or reject a candidate."""
	if confidence > HIGH_CONF:
		return {"action": "accept", "reason": "confidence_above_threshold"}
	if confidence < LOW_CONF:
		return {"action": "reject", "reason": "confidence_below_minimum"}
	if round_number >= MAX_ROUNDS:
		return {"action": "reject", "reason": "max_rounds_reached"}
	return {"action": "retry", "reason": "confidence_in_retry_band"}
