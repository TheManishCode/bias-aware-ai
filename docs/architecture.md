# Architecture

BRAVE-AI Pipeline:

Input
-> Bias Detection Engine
-> Context Retrieval with type coverage
-> Grounded Reasoning Chain (GRC)
-> Multi-Agent Deliberation
-> HalluGuard Verification
-> ThinkBrake Control
-> Output

Uncertainty Output:
If confidence < threshold:
-> Return warning: "Explanation may be unreliable"

Feedback Loop:
If confidence < threshold:
-> Increase retrieval depth
-> Regenerate explanation once

Constraints:
- Max 2 rounds
- Max 3 candidate explanations
- Required document types: definition, rule, interpretation
- Optional document type: failure_mode
