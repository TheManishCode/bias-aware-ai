# BRAVE-AI

BRAVE-AI is a bias-aware, verifiable multi-agent framework for reliable AI explanations.

## Paper Focus

This repository mirrors the conference-style BRAVE-AI draft and implements the same system idea in code: bias detection, grounded reasoning, multi-agent deliberation, HalluGuard verification, and ThinkBrake control.

## Core Flow

Input -> Bias Detection Engine -> Context Retrieval -> Grounded Reasoning Chain ->
Multi-Agent Deliberation -> HalluGuard Verification -> ThinkBrake Control -> Output

If confidence falls below threshold, the system increases retrieval depth and regenerates once.

## Key Design Files

- docs/system_overview.md
- docs/architecture.md
- docs/modules.md
- docs/evaluation.md
- docs/prompts.md
- configs/pipeline.yaml
- prompts/*.txt

## BRAVE-AI Paper Sections

1. Abstract
2. Introduction
3. Related Work
4. System Overview
5. Methodology
6. Experiments
7. Results
8. Discussion
9. Future Work
10. Conclusion

## Implementation Notes

- Modular Python backend
- Separate services for bias, retrieval, generation, verification, and control
- Clean API boundaries between orchestration layers
- Structured JSON outputs for frontend and audit tooling

## Suggested Stack

- Backend: Python (FastAPI)
- LLM: Local model runtime, such as Ollama
- Vector DB: Chroma or FAISS
- Embeddings: sentence-transformers

## Docker (One Command)

From the repository root, run:

```bash
docker compose up --build
```

This starts both services:

- Frontend: http://localhost:3000
- Backend: http://localhost:8000
