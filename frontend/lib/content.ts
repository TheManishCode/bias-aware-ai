export const navItems = [
  { id: "hero", label: "Abstract" },
  { id: "problem", label: "Introduction" },
  { id: "failure", label: "Related Work" },
  { id: "solution", label: "System Overview" },
  { id: "architecture", label: "Methodology" },
  { id: "simulation", label: "Experiments" },
  { id: "use-cases", label: "Results" },
  { id: "impact", label: "Discussion" },
  { id: "future", label: "Future Work" },
  { id: "closing", label: "Conclusion" },
];

export const problemCards = [
  {
    id: "hallucinations",
    title: "Hallucinations",
    metric: "Stress suite",
    eyebrow: "Abstract claim",
    description:
      "Large language models can produce polished answers even when the evidence is thin, stale, or missing entirely.",
  },
  {
    id: "bias",
    title: "Bias",
    metric: "Adult dataset",
    eyebrow: "Introduction claim",
    description:
      "Decision systems can quietly amplify historical imbalance across hiring, lending, and public services.",
  },
  {
    id: "trust",
    title: "Verifiability",
    metric: "Claim-level",
    eyebrow: "System need",
    description:
      "Most AI products optimize for fluency instead of safety, leaving no checkpoint before a risky answer ships.",
  },
];

export const failureModes = [
  "Baseline LLMs can produce fluent but unsupported claims.",
  "Standard RAG improves grounding but does not guarantee claim verification.",
  "Fairness checks are often decoupled from explanation generation.",
  "Weak observability leaves teams unable to explain why a model answered or refused.",
];

export const solutionModules = [
  {
    name: "Bias Detection Engine",
    summary: "Quantifies group-level disparity before explanation begins.",
    accent: "from-aurora-rose/55 to-aurora-amber/20",
  },
  {
    name: "Grounded Reasoning Chain",
    summary: "Forces structured, evidence-bound explanation instead of free-form guesswork.",
    accent: "from-aurora-blue/50 to-aurora-amber/20",
  },
  {
    name: "HalluGuard",
    summary: "Scores claim-level support and triggers rejection when grounding collapses.",
    accent: "from-aurora-purple/45 to-aurora-rose/20",
  },
  {
    name: "ThinkBrake",
    summary: "Caps reasoning loops, escalates uncertainty, and stops overconfident drift.",
    accent: "from-aurora-amber/45 to-aurora-blue/20",
  },
];

export const architectureModules = [
  {
    id: "input",
    title: "Input Envelope",
    kicker: "Step 01",
    insight:
      "Every request is normalized into a structured evaluation packet before the model sees it.",
    bullets: [
      "User query + task framing",
      "Bias summary and scenario context",
      "Traceable request metadata",
    ],
  },
  {
    id: "bias",
    title: "Bias Detection",
    kicker: "Step 02",
    insight:
      "The system computes measurable disparity first so the explanation starts from evidence, not storytelling.",
    bullets: [
      "Demographic parity signal",
      "Tiered bias strength classification",
      "Metric-aware language constraints",
    ],
  },
  {
    id: "grc",
    title: "Context + GRC",
    kicker: "Step 03",
    insight:
      "Retrieval and grounded reasoning chain produce a constrained explanation candidate set.",
    bullets: [
      "Type-aware retrieval",
      "Three-run consensus generation",
      "Output cleaning and structure checks",
    ],
  },
  {
    id: "guard",
    title: "HalluGuard",
    kicker: "Step 04",
    insight:
      "Claim-level support is verified before a final answer can clear BRAVE-AI verification.",
    bullets: [
      "Support scoring for each claim",
      "Weak-grounding warnings",
      "Sub-0.3 confidence hard rejection",
    ],
  },
  {
    id: "brake",
    title: "ThinkBrake",
    kicker: "Step 05",
    insight:
      "A final control loop chooses accept, retry, warn, or reject using confidence and bias strength.",
    bullets: [
      "Max two reasoning rounds",
      "Weak-tier confidence floor",
      "Consistency enforcement between flag and explanation",
    ],
  },
  {
    id: "output",
    title: "Trusted Output",
    kicker: "Step 06",
    insight:
      "The answer ships with evidence, confidence, warnings, and a trace that a product team can audit.",
    bullets: [
      "Structured result payload",
      "Evidence-backed explanation",
      "Warnings + trace log for governance",
    ],
  },
];

export const noveltyCards = [
  {
    title: "GRC",
    description:
      "Grounded Reasoning Chain enforces a structured sequence from metric interpretation to rule application and conclusion.",
  },
  {
    title: "HalluGuard",
    description:
      "Claim-level verification scores support before a polished answer is allowed to ship.",
  },
  {
    title: "ThinkBrake",
    description:
      "Reasoning control limits depth, length, and overconfident drift before output.",
  },
];

export const useCases = [
  {
    title: "Grounded reasoning",
    description:
      "The GRC sequence keeps explanations evidence-bound rather than free-form.",
  },
  {
    title: "Claim verification",
    description:
      "HalluGuard extracts claims, checks support, and reduces confidence when grounding fails.",
  },
  {
    title: "Reasoning control",
    description:
      "ThinkBrake caps rounds and candidate count so outputs stay concise and controlled.",
  },
  {
    title: "Hallucination stress testing",
    description:
      "No-context and contradictory prompts quantify robustness, rejection, and calibration.",
  },
];

export const impactStats = [
  {
    label: "Insertion point",
    value: "Pre-answer",
    note: "Verification happens before the system persuades.",
  },
  {
    label: "Decision outcomes",
    value: "Answer / Warn / Reject",
    note: "Products can operationalize uncertainty instead of hiding it.",
  },
  {
    label: "Research signal",
    value: "Multi-layer",
    note: "Bias, grounding, verification, and control are measured together.",
  },
];

export const futureRoadmap = [
  "Adaptive retrieval depth based on confidence and risk.",
  "Real-time regulatory dashboards for explainability and fairness audits.",
  "Autonomous auditing agents for continuous stress testing.",
];
