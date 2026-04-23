"""Static audit manifest for development provenance and transparency.

Provides a machine-readable and user-visible record of:
 • Data sources and their origins (UCI, Google, Microsoft, IBM)
 • Training and collection methodology
 • Toolkits and frameworks integrated
 • Pipeline capabilities and version info
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _count_kb_sources() -> dict[str, int]:
	"""Count knowledge base entries grouped by source file."""
	kb_path = Path(__file__).resolve().parents[2] / "data" / "knowledge_base" / "knowledge_base.jsonl"
	counts: dict[str, int] = {}
	try:
		with kb_path.open("r", encoding="utf-8") as fh:
			for line in fh:
				line = line.strip()
				if line:
					entry = json.loads(line)
					source = entry.get("source", "unknown")
					counts[source] = counts.get(source, 0) + 1
	except FileNotFoundError:
		pass
	return counts


def _count_research_papers() -> int:
	papers_dir = Path(__file__).resolve().parents[2] / "data" / "Research Papers for RAG"
	if papers_dir.is_dir():
		return sum(1 for f in papers_dir.iterdir() if f.suffix == ".pdf")
	return 0


def get_manifest() -> dict[str, Any]:
	"""Return the full audit manifest with detailed provenance."""
	kb_sources = _count_kb_sources()
	paper_count = _count_research_papers()

	return {
		"system": {
			"name": "BRAVE-AI — Bias-Aware Verifiable Multi-Agent Framework",
			"version": "2.1.0",
			"architecture": "Bias detection + GRC + multi-agent verification + control",
			"last_audit": "2024-04-22",
		},
		"provenance": {
			"data_collection": {
				"methodology": "Aggregated from the UCI Adult dataset, public responsible AI frameworks, and curated research papers.",
				"collection_date": "2024-04 (Latest Knowledge Base Expansion)",
				"cleaning_process": "UCI Adult dataset was pre-processed to handle missing values ('?') by removal and encoding sensitive attributes for parity analysis.",
			},
			"training_and_alignment": {
				"llm_base": "Local Ollama + deterministic orchestration",
				"alignment_technique": "Grounded Reasoning Chain (GRC) with role-bound multi-agent deliberation.",
				"verification_loops": "Deterministic bias summary injection followed by HalluGuard claim-level verification and ThinkBrake control.",
			}
		},
		"data_sources": [
			{
				"name": "UCI Adult Census Dataset",
				"description": "Primary demographic dataset for bias testing. Collected from 1994 US Census records.",
				"origin": "UCI Machine Learning Repository",
				"url": "https://archive.ics.uci.edu/dataset/2/adult",
				"details": "Used for 'Static Bias Signal' in the pipeline (male/female income disparity).",
				"license": "CC BY 4.0",
			},
			{
				"name": "Google Responsible AI (RAI)",
				"description": "Sourced from PAIR guidelines, Model Cards framework, and RAI Toolkit documentation.",
				"origin": "Google AI / DeepMind",
				"url": "https://ai.google.dev/responsible",
				"entries_in_kb": sum(v for k, v in kb_sources.items() if "google" in k.lower()),
				"details": "Provides the 'Redlines' and 'Transparency Principles' for the GRC agent.",
			},
			{
				"name": "Microsoft RAI Standard",
				"description": "Sourced from Microsoft's Responsible AI Standard v2.0 and HAX Toolkit.",
				"origin": "Microsoft Research",
				"url": "https://www.microsoft.com/en-us/ai/responsible-ai",
				"entries_in_kb": sum(v for k, v in kb_sources.items() if "microsoft" in k.lower()),
				"details": "Used for 'Accountability Metrics' and 'Human-AI Interaction' design patterns.",
			},
			{
				"name": "IBM Trusted AI Stack",
				"description": "Integrated AIF360 (Fairness), AIX360 (Explainability), and Factsheets 360.",
				"origin": "IBM Research",
				"url": "https://aif360.mybluemix.net/",
				"entries_in_kb": sum(v for k, v in kb_sources.items() if "ibm" in k.lower()),
				"details": "Core logic for Disparate Impact and Statistical Parity metrics in the Audit console.",
			},
			{
				"name": "Academic Research Library",
				"description": f"{paper_count} peer-reviewed papers on bias mitigation and XAI.",
				"origin": "ACM, NeurIPS, arXiv",
				"includes": [
					"Retiring Adult: New Datasets for Fair ML (NeurIPS 2021)",
					"Satisfying Real-World Goals with Dataset Constraints (NeurIPS 2016)",
					"Worldwide AI Ethics Guidelines Review",
				],
			},
		],
		"toolkits": [
			{
				"name": "AIF360 (IBM-Compatible)",
				"role": "Real-time bias metrics (Disparate Impact, Theil Index).",
			},
			{
				"name": "AIX360 (Concept)",
				"role": "Structured Reasoning Chains (GRC) for local interpretability.",
			},
			{
				"name": "HalluGuard (Custom)",
				"role": "Claim-level evidence grounding verification.",
			}
		]
	}
