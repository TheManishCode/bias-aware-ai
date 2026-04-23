# Prompt Design Rules

All agents must:
- Return structured JSON
- Avoid long reasoning chains
- Stay under defined token limits

## Explanation Agent
Generate 2-3 different explanations using provided context.

## Critic Agent
Identify logical flaws and inconsistencies.

## Evidence Agent
Check whether explanation is supported by retrieved documents.

## Fairness Agent
Check if explanation correctly identifies bias.

## HalluGuard
Break explanation into claims and verify each claim.

## ThinkBrake
Ensure output is concise and controlled.
