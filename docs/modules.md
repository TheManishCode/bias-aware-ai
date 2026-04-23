# Modules

## Bias Detection Engine
- Input: dataset + predictions
- Output: disparity metrics and bias flag
- Methods:
	- demographic parity
	- statistical parity difference
	- disparate impact

## Retrieval Layer
- Input: query
- Output: top-k documents with type filtering
- Uses embeddings + vector DB
- Required types:
	- definition
	- rule
	- interpretation
- Optional type:
	- failure_mode

## Grounded Reasoning Chain
- Input: retrieved evidence + bias summary
- Output: structured explanation candidate
- Enforces evidence-bound reasoning

## Multi-Agent Deliberation
- Explanation Agent: generates candidate explanation
- Critic Agent: finds logical flaws
- Evidence Agent: checks grounding
- Fairness Agent: checks bias alignment

## HalluGuard
- Extract claims
- Match with documents
- Output schema:
	- claims: ["..."]
	- supported: [true, false]
	- confidence: 0.0-1.0
	- warning: "Explanation may be unreliable" when confidence is low

## ThinkBrake
- Limit tokens
- Limit reasoning steps
- Prevent overconfident or verbose outputs

## Feedback Loop
- If confidence < threshold:
	- increase k
	- regenerate once
	- return uncertainty warning in final output
