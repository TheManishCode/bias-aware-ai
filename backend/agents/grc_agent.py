"""Grounded reasoning chain agent."""

from __future__ import annotations

from typing import Any

from backend.llm.hybrid_client import generate
from backend.llm.llm_utils import llm_text_call


def _build_context(retrieved_documents: list[dict[str, Any]]) -> str:
	lines: list[str] = []
	for index, document in enumerate(retrieved_documents, start=1):
		doc_type = document.get("type", "unknown")
		source = document.get("source", "unknown")
		content = str(document.get("content", "")).strip()
		lines.append(f"{index}. [{doc_type}] ({source}) {content}")
	return "\n".join(lines)


def _key_phrases(retrieved_documents: list[dict[str, Any]]) -> str:
	"""Extract short quotable phrases from each retrieved document."""
	phrases: list[str] = []
	for document in retrieved_documents[:5]:
		content = str(document.get("content", "")).strip()
		if content:
			phrases.append(f'- "{content}"')
	return "\n".join(phrases) if phrases else "- (no extracted phrases)"


def generate_grc(
	decision_input: str,
	retrieved_documents: list[dict[str, Any]],
	bias_context: dict[str, Any],
) -> str:
	"""Generate a grounded explanation using an explicit reasoning chain."""
	context_block = _build_context(retrieved_documents)
	if not context_block.strip():
		return "INSUFFICIENT_CONTEXT"

	phrase_block = _key_phrases(retrieved_documents)

	prompt = f"""
You MUST follow this reasoning structure strictly.

Step 1: Identify the values
- Male rate: {bias_context.get("male_rate", 0.0)}
- Female rate: {bias_context.get("female_rate", 0.0)}

Step 2: Compute difference
- Difference: {bias_context.get("difference", 0.0)}

Step 3: Apply rule from context
- Use ONLY the provided context

Decision input:
{decision_input}

Context:
{context_block}

Key evidence phrases you MUST quote or closely paraphrase in your answer:
{phrase_block}

Step 4: Final conclusion
- State if bias exists

Rules:
- Do NOT skip steps
- Do NOT use external knowledge
- If context is unavailable entirely, return exactly INSUFFICIENT_CONTEXT
- If context is limited, still produce reasoning, explicitly state uncertainty, and say confidence is low
- Use demographic parity language: selection rate, positive outcome rate
- Do NOT use error-rate terminology
- Keep the output concise
- You MUST include at least two phrases from the "Key evidence phrases" section above, quoted or closely paraphrased, so the answer is grounded in retrieved evidence
- Use this final format exactly:
  Sentence 1: male selection rate, female selection rate, difference
  Sentence 2: whether bias exists, citing a specific context phrase
  Sentence 3: explain the cause using another specific context phrase
- Return ONLY the final 3-sentence explanation
- Do NOT include meta text such as:
  "I will follow the structure", "Sentence 1", "Sentence 2", "Sentence 3", "Here is my output"
Return plain text only.
""".strip()

	return llm_text_call(
		prompt,
		lambda: "INSUFFICIENT_CONTEXT",
		context_label="grc_generation",
	)
