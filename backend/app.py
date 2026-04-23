"""Backend API entrypoint for the BRAVE-AI analysis system."""

from __future__ import annotations

import os
from dotenv import load_dotenv
load_dotenv()  # Load .env BEFORE any backend imports so agents pick up FAST_REVIEW_MODE etc.

import hashlib
import re
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from functools import lru_cache
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from backend.orchestrator.pipeline import build_transparency_fallback, run
from backend.services.bias import bias_report, load_clean_adult
from backend.services.audit import get_manifest as get_audit_manifest
from backend.services.feedback import record_feedback, get_feedback_summary
from backend.services import aif360_metrics


ANALYZE_TIMEOUT_SECONDS = int(os.getenv("ANALYZE_TIMEOUT_SECONDS", "180"))
STRICT_PIPELINE_MODE = os.getenv("STRICT_PIPELINE_MODE", "0") == "1"
PIPELINE_CACHE_MAX = int(os.getenv("PIPELINE_CACHE_MAX", "32"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "300"))


# ---------------------------------------------------------------------------
# Pipeline result cache — avoids redundant LLM calls for repeated queries
# ---------------------------------------------------------------------------
_pipeline_cache: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
_cache_lock = threading.Lock()
_inflight: dict[str, threading.Event] = {}
_inflight_results: dict[str, dict[str, Any]] = {}
_feedback_version = 0

# Metrics
_metrics = {
	"total_requests": 0,
	"cache_hits": 0,
	"degraded_count": 0,
	"latencies": [],
}
_metrics_lock = threading.Lock()


def _normalize_query(query: str) -> str:
	"""Normalize query for consistent cache key generation."""
	return re.sub(r"\s+", " ", query.lower().strip())


def _cache_key(query: str) -> str:
	normalized = _normalize_query(query)
	return hashlib.sha256(f"{normalized}:{_feedback_version}".encode("utf-8")).hexdigest()


def _cache_get(key: str) -> dict[str, Any] | None:
	now = time.time()
	with _cache_lock:
		if key in _pipeline_cache:
			ts, result = _pipeline_cache[key]
			if now - ts < CACHE_TTL_SECONDS:
				_pipeline_cache.move_to_end(key)
				return result
			else:
				# Expired
				del _pipeline_cache[key]
	return None


def _cache_put(key: str, result: dict[str, Any]) -> None:
	with _cache_lock:
		_pipeline_cache[key] = (time.time(), result)
		_pipeline_cache.move_to_end(key)
		while len(_pipeline_cache) > PIPELINE_CACHE_MAX:
			_pipeline_cache.popitem(last=False)


class AnalyzeRequest(BaseModel):
	"""Incoming request payload for analysis."""

	input: str = Field(..., min_length=1, description="User query or decision context")


class FeedbackRequest(BaseModel):
	"""Incoming feedback payload for claim-level accept/reject."""

	claim: str = Field(..., min_length=1, description="The claim text to provide feedback on")
	accepted: bool = Field(..., description="Whether the user accepted or rejected this claim")


class EvidenceItem(BaseModel):
	"""Evidence item exposed to the frontend."""

	content: str


class AnalyzeResponse(BaseModel):
	"""Response schema consumed by the frontend simulation panel."""

	explanation: str
	confidence: float
	bias_detected: bool
	evidence_used: list[EvidenceItem]
	warnings: list[str]
	trace: dict[str, Any]
	is_cached: bool = False
	mode: str = "ok"


app = FastAPI(title="BRAVE-AI Backend", version="2.0.0")


@app.on_event("startup")
def _startup_checks() -> None:
	"""Run basic health checks and warm up cache on startup."""
	import urllib.request
	import urllib.parse
	ollama_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/generate")
	# Extract just the host:port for the health check
	parsed = urllib.parse.urlparse(ollama_url)
	health_url = f"{parsed.scheme}://{parsed.netloc}"
	try:
		urllib.request.urlopen(health_url, timeout=3)
		print(f"[STARTUP] ✅ Ollama is running at {health_url}")
	except Exception:
		print(f"[STARTUP] ⚠️  Ollama is NOT reachable at {health_url} — LLM agents will fail. Run: ollama serve")

	# Warm up cache in background so server starts accepting requests immediately
	def _warmup():
		warm_queries = [
			"Explain bias where male=0.31 and female=0.11 in a hiring recommendation setting.",
			"Explain bias in loan approval where male selection rate is higher than female.",
		]
		bias_summary = _cached_bias_summary()
		for q in warm_queries:
			try:
				result = run(decision_input=q, bias_summary=bias_summary)
				key = _cache_key(q)
				mode = str(result.get("mode", "ok"))
				if mode not in ("error", "degraded", "rejected"):
					_cache_put(key, result)
					print(f"[WARMUP] ✅ cached: {q[:50]}...")
				else:
					print(f"[WARMUP] ⚠️  skipped (mode={mode}): {q[:50]}...")
			except Exception as exc:
				print(f"[WARMUP] ⚠️  failed: {q[:50]}... ({exc})")

	threading.Thread(target=_warmup, daemon=True).start()


@lru_cache(maxsize=1)
def _cached_bias_summary() -> dict:
	"""Load and cache dataset-level bias summary for low-latency API responses."""
	dataframe = load_clean_adult()
	return bias_report(dataframe)


def _record_latency(latency: float, is_degraded: bool) -> None:
	with _metrics_lock:
		_metrics["total_requests"] += 1
		_metrics["latencies"].append(round(latency, 3))
		if len(_metrics["latencies"]) > 100:
			_metrics["latencies"] = _metrics["latencies"][-100:]
		if is_degraded:
			_metrics["degraded_count"] += 1


def _get_metrics() -> dict[str, Any]:
	with _metrics_lock:
		total = _metrics["total_requests"]
		hits = _metrics["cache_hits"]
		lats = list(_metrics["latencies"])
		degraded = _metrics["degraded_count"]
	return {
		"total_requests": total,
		"cache_hits": hits,
		"cache_hit_rate": round(hits / max(1, total), 3),
		"avg_latency_s": round(sum(lats) / max(1, len(lats)), 3) if lats else 0,
		"degraded_count": degraded,
		"degraded_pct": round(degraded / max(1, total), 3),
	}


@app.get("/health")
def health() -> dict[str, str]:
	"""Simple healthcheck for local development."""
	return {"status": "ok"}


@app.get("/audit")
def audit() -> dict[str, Any]:
	"""Return development audit manifest with data provenance and toolkit info."""
	manifest = get_audit_manifest()
	manifest["aif360_metrics"] = aif360_metrics.compute()
	manifest["feedback"] = get_feedback_summary()
	manifest["system_metrics"] = _get_metrics()
	return manifest


@app.post("/feedback")
def feedback(request: FeedbackRequest) -> dict[str, Any]:
	"""Record user feedback for a specific claim."""
	global _feedback_version
	record_feedback(claim=request.claim, accepted=request.accepted)
	with _cache_lock:
		_feedback_version += 1
	return {
		"status": "ok",
		"claim": request.claim,
		"accepted": request.accepted,
		"summary": get_feedback_summary(),
	}


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest) -> AnalyzeResponse:
	"""Run the full backend pipeline and return frontend-safe fields."""
	started = time.time()
	query = request.input.strip()
	if not query:
		raise HTTPException(status_code=400, detail="Input cannot be empty")

	# Check cache first
	key = _cache_key(query)
	cached = _cache_get(key)
	if cached is not None:
		print(f"[CACHE] hit for query hash {key[:8]}...")
		with _metrics_lock:
			_metrics["cache_hits"] += 1
		pipeline_result = cached
		is_cached = True
	else:
		# Stampede guard — if same query is already in-flight, wait for it
		wait_event = None
		with _cache_lock:
			if key in _inflight:
				wait_event = _inflight[key]

		if wait_event is not None:
			print(f"[STAMPEDE] waiting on in-flight query {key[:8]}...")
			wait_event.wait(timeout=ANALYZE_TIMEOUT_SECONDS)
			# Check if the result was cached by the first request
			cached_after_wait = _cache_get(key)
			if cached_after_wait is not None:
				with _metrics_lock:
					_metrics["cache_hits"] += 1
				pipeline_result = cached_after_wait
				is_cached = True
			else:
				# First request failed or wasn't cached, run fresh
				is_cached = False
				pipeline_result = _run_pipeline(query)
		else:
			is_cached = False
			# Register as in-flight
			event = threading.Event()
			with _cache_lock:
				_inflight[key] = event
			try:
				pipeline_result = _run_pipeline(query)
			finally:
				with _cache_lock:
					_inflight.pop(key, None)
				event.set()

		# Cache non-degraded, non-error results
		is_degraded = any(
			"fallback" in str(w).lower() or "did not complete" in str(w).lower()
			for w in pipeline_result.get("warnings", [])
		)
		mode = str(pipeline_result.get("mode", "ok"))
		if not is_degraded and mode not in ("error", "degraded", "rejected"):
			_cache_put(key, pipeline_result)

		_record_latency(time.time() - started, is_degraded)

	evidence_items = [
		EvidenceItem(content=str(item.get("content", "")))
		for item in pipeline_result.get("evidence_used", [])
		if str(item.get("content", "")).strip()
	]

	trace = dict(pipeline_result.get("trace", {}))
	trace["aif360_metrics"] = aif360_metrics.compute()
	trace["system_metrics"] = _get_metrics()

	return AnalyzeResponse(
		explanation=str(pipeline_result.get("explanation", "")),
		confidence=float(pipeline_result.get("confidence", 0.0)),
		bias_detected=bool(pipeline_result.get("bias_detected", False)),
		evidence_used=evidence_items,
		warnings=[str(w) for w in pipeline_result.get("warnings", [])],
		trace=trace,
		is_cached=is_cached,
		mode=str(pipeline_result.get("mode", "ok")),
	)


def _run_pipeline(query: str) -> dict[str, Any]:
	"""Execute the actual pipeline in a thread with timeout."""
	executor: ThreadPoolExecutor | None = None
	future = None
	bias_summary = _cached_bias_summary()
	try:
		executor = ThreadPoolExecutor(max_workers=1)
		future = executor.submit(run, decision_input=query, bias_summary=bias_summary)
		pipeline_result = future.result(timeout=ANALYZE_TIMEOUT_SECONDS)
	except FutureTimeoutError as exc:
		if future is not None:
			future.cancel()
		if executor is not None:
			executor.shutdown(wait=False, cancel_futures=True)
		if STRICT_PIPELINE_MODE:
			raise HTTPException(
				status_code=504,
				detail=(
					f"Pipeline timed out after {ANALYZE_TIMEOUT_SECONDS}s. "
					"Enable provider diagnostics and reduce latency in candidate/review generation."
				),
			) from exc
		pipeline_result = build_transparency_fallback(
			decision_input=query,
			bias_summary=bias_summary,
			reason=(
				"the full model pipeline exceeded the local response deadline. "
				"Check Ollama status or reduce model latency"
			),
		)
	except Exception as exc:  # pragma: no cover - defensive API boundary
		if executor is not None:
			executor.shutdown(wait=False, cancel_futures=True)
		if STRICT_PIPELINE_MODE:
			raise HTTPException(
				status_code=500,
				detail=f"Full pipeline failed: {exc}",
			) from exc
		pipeline_result = build_transparency_fallback(
			decision_input=query,
			bias_summary=bias_summary,
			reason=f"the full model pipeline failed with: {exc}",
		)
	else:
		if executor is not None:
			executor.shutdown(wait=False, cancel_futures=True)
	return pipeline_result
