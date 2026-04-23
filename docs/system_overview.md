# System Overview

BRAVE-AI is a bias-aware, verifiable multi-agent framework for reliable AI explanations with:

1. Bias Detection Engine
	- Statistical fairness metrics and disparity classification
2. Context Retrieval
	- Retrieves top-k and enforces type coverage for definition, rule, interpretation, and optional failure_mode evidence
3. Grounded Reasoning Chain
	- Constrains the explanation into evidence-bound reasoning steps
4. Multi-Agent Deliberation
	- Explanation Agent
	- Critic Agent
	- Evidence Agent
	- Fairness Agent
5. HalluGuard
	- Claim extraction
	- Claim-level support array
	- Confidence scoring
	- Uncertainty warning when confidence is below threshold
6. ThinkBrake
	- Limits reasoning steps
	- Controls output length
7. Feedback Loop
	- If confidence is low, refine retrieval and regenerate once

Goal:
Produce grounded, fair, and verifiable explanations for AI decisions.
