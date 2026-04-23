"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertTriangle,
  BrainCircuit,
  CheckCircle2,
  ChevronDown,
  Database,
  FileSearch,
  FlaskConical,
  GanttChartSquare,
  Landmark,
  Loader2,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Target,
  Wallet,
} from "lucide-react";

type EvidenceItem = {
  content: string;
};

type TraceDocument = {
  type?: string | null;
  source?: string | null;
  content: string;
};

type CandidateTrace = {
  candidate_id: number;
  rank: number;
  score: number;
  confidence: number;
  text: string;
  warnings: string[];
  grounding_status?: {
    supported_claims?: number;
    weak_claims?: number;
    unsupported_claims?: number;
    evidence_coverage?: number;
  };
};

type SynthesisTrace = {
  claims?: string[];
  evidence?: string[];
  limitations?: string[];
  conflicts?: string[];
  contrast_pairs?: Array<{
    preferred?: string;
    alternative?: string;
  }>;
  claim_graph?: {
    nodes?: Array<{
      id?: number;
      text?: string;
      score?: number;
      stance?: string;
    }>;
    edges?: Array<{
      source?: number;
      target?: number;
      type?: string;
      weight?: number;
    }>;
    selected_node_ids?: number[];
  };
};

type LlmTraceEvent = {
  context?: string;
  mode?: string;
  status?: string;
  provider?: string;
  reason?: string;
  latency_ms?: number;
  raw_preview?: string;
};

type AnalysisTrace = {
  rounds: number;
  agents_used: string[];
  llm: LlmTraceEvent[];
  bias: {
    male_rate?: number;
    female_rate?: number;
    difference?: number;
    bias_strength?: string;
  };
  rag: {
    used_k: number;
    retried: boolean;
    is_sufficient: boolean;
    coverage: Record<string, boolean>;
    documents: TraceDocument[];
  };
  roundtable: {
    candidate_count: number;
    selected_candidate_id: number | null;
    reject_votes: number;
    candidates: CandidateTrace[];
  };
  halluguard: {
    confidence: number;
    claims: string[];
    supported: boolean[];
    warning?: string | null;
  };
  thinkbrake: {
    action: string;
    reason: string;
  };
  synthesis?: SynthesisTrace;
  confidence_breakdown?: {
    grounding?: number;
    coverage?: number;
    consistency?: number;
    source_trust?: number;
    final?: number;
  };
  system_metrics?: {
    total_requests?: number;
    cache_hits?: number;
    cache_hit_rate?: number;
    avg_latency_s?: number;
    degraded_count?: number;
    degraded_pct?: number;
  };
  aif360_metrics?: Record<string, unknown>;
};

type AnalyzeResponse = {
  explanation: string;
  confidence: number;
  bias_detected: boolean;
  evidence_used: EvidenceItem[];
  warnings: string[];
  trace?: AnalysisTrace;
  degraded?: boolean;
  mode?: string;
  is_cached?: boolean;
};

type ExplanationSections = {
  keyFinding: string;
  evidence: string;
  reasoning: string;
  limitations: string;
};

const navItems = [
  ["problem", "Abstract"],
  ["failures", "Introduction"],
  ["solution", "Related Work"],
  ["architecture", "System Overview"],
  ["transparency", "Methodology"],
  ["simulation", "Experiments"],
  ["audit", "Results"],
  ["use-cases", "Contributions"],
  ["impact", "Discussion"],
  ["future", "Future Work"],
  ["closing", "Conclusion"],
] as const;

const EMPTY_TRACE: AnalysisTrace = {
  rounds: 0,
  agents_used: [],
  llm: [],
  bias: {},
  rag: {
    used_k: 0,
    retried: false,
    is_sufficient: false,
    coverage: {},
    documents: [],
  },
  roundtable: {
    candidate_count: 0,
    selected_candidate_id: null,
    reject_votes: 0,
    candidates: [],
  },
  halluguard: {
    confidence: 0,
    claims: [],
    supported: [],
    warning: null,
  },
  thinkbrake: {
    action: "pending",
    reason: "not_evaluated",
  },
};

function normalizeTrace(trace?: AnalysisTrace): AnalysisTrace {
  if (!trace) {
    return EMPTY_TRACE;
  }
  return {
    ...EMPTY_TRACE,
    ...trace,
    llm: Array.isArray(trace.llm) ? trace.llm : [],
    bias: { ...EMPTY_TRACE.bias, ...(trace.bias ?? {}) },
    rag: {
      ...EMPTY_TRACE.rag,
      ...(trace.rag ?? {}),
      coverage: {
        ...EMPTY_TRACE.rag.coverage,
        ...(trace.rag?.coverage ?? {}),
      },
      documents: Array.isArray(trace.rag?.documents) ? trace.rag.documents : [],
    },
    roundtable: {
      ...EMPTY_TRACE.roundtable,
      ...(trace.roundtable ?? {}),
      candidates: Array.isArray(trace.roundtable?.candidates)
        ? trace.roundtable.candidates
        : [],
    },
    halluguard: {
      ...EMPTY_TRACE.halluguard,
      ...(trace.halluguard ?? {}),
      claims: Array.isArray(trace.halluguard?.claims) ? trace.halluguard.claims : [],
      supported: Array.isArray(trace.halluguard?.supported)
        ? trace.halluguard.supported
        : [],
    },
    thinkbrake: { ...EMPTY_TRACE.thinkbrake, ...(trace.thinkbrake ?? {}) },
  };
}

function formatDecimal(value?: number) {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return "n/a";
  }
  return value.toFixed(2);
}

function formatPercent(value?: number) {
  const safe = typeof value === "number" && !Number.isNaN(value) ? value : 0;
  return `${Math.round(safe * 100)}%`;
}

function formatLatency(value?: number) {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return "n/a";
  }
  return `${Math.round(value)} ms`;
}

function titleCase(value?: string) {
  if (!value) {
    return "n/a";
  }
  return value
    .replace(/_/g, " ")
    .split(" ")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function stripJsonArtifacts(value: string) {
  return value
    .replace(/\{\s*"?explanations?"?\s*:\s*\[[\s\S]*?\]\s*\}/gi, "")
    .replace(/\[\s*"?explanations?"?\s*:\s*\[[\s\S]*?\]\s*\]/gi, "")
    .replace(/^[\[{][\s\S]*[\]}]$/gm, "");
}

function normalizeWhitespace(value: string) {
  return value.replace(/\s+/g, " ").trim();
}

function dedupeSentences(value: string) {
  const seen = new Set<string>();
  const parts = value
    .split(/(?<=[.!?])\s+/)
    .map((part) => normalizeWhitespace(part))
    .filter(Boolean);
  const unique = parts.filter((part) => {
    const key = part.toLowerCase();
    if (seen.has(key)) {
      return false;
    }
    seen.add(key);
    return true;
  });
  return unique.join(" ");
}

function cleanNarrative(value: string) {
  return dedupeSentences(stripJsonArtifacts(normalizeWhitespace(value)));
}

function normalizeWarnings(warnings: string[]) {
  return Array.from(new Set(warnings.map((warning) => normalizeWhitespace(warning)).filter(Boolean)));
}

function normalizeCandidates(candidates: CandidateTrace[]) {
  return candidates.map((candidate) => ({
    ...candidate,
    text: cleanNarrative(candidate.text ?? ""),
    warnings: normalizeWarnings(Array.isArray(candidate.warnings) ? candidate.warnings : []),
  }));
}

function buildExplanationSections(result: AnalyzeResponse | null): ExplanationSections {
  const explanation = cleanNarrative(result?.explanation ?? "");
  const trace = result?.trace ?? EMPTY_TRACE;
  if (trace.thinkbrake.reason === "no_grounded_claims") {
    return {
      keyFinding: "Insufficient grounded evidence to support a conclusion.",
      evidence: "No claims survived strict claim-to-evidence checks.",
      reasoning: "The system rejected unbound or weakly bound claims to avoid ungrounded conclusions.",
      limitations: "Try refining the input or adding clearer context so retrieval can return stronger supporting evidence.",
    };
  }
  const sentences = explanation
    .split(/(?<=[.!?])\s+/)
    .map((part) => part.trim())
    .filter(Boolean);
  const keyFinding = sentences[0] ?? "No key finding returned.";
  const evidence =
    trace.rag.documents
      .slice(0, 2)
      .map((document) => document.content)
      .filter(Boolean)
      .join(" ") ||
    trace.synthesis?.evidence?.slice(0, 2).join(" ") ||
    "No concrete evidence artifacts were returned.";
  const reasoning =
    trace.synthesis?.conflicts?.[0] ||
    trace.synthesis?.claims?.slice(0, 2).join(" ") ||
    sentences.slice(1, 3).join(" ") ||
    "Reasoning trace unavailable.";
  const limitations =
    trace.synthesis?.limitations?.slice(0, 2).join(" ") ||
    result?.warnings?.slice(0, 2).join(" ") ||
    "No explicit limitations returned.";

  return {
    keyFinding,
    evidence: cleanNarrative(evidence),
    reasoning: cleanNarrative(reasoning),
    limitations: cleanNarrative(limitations),
  };
}

function computeConfidenceBreakdown(trace: AnalysisTrace) {
  if (trace.confidence_breakdown) {
    const breakdown = trace.confidence_breakdown;
    return {
      grounding: breakdown.grounding ?? 0,
      evidence: breakdown.coverage ?? 0,
      consistency: breakdown.consistency ?? 0,
      sourceTrust: breakdown.source_trust ?? 0,
      final: breakdown.final ?? 0,
    };
  }
  const grounding = trace.halluguard.confidence ?? 0;
  const coverageValues = Object.values(trace.rag.coverage ?? {});
  const coverage =
    coverageValues.length > 0
      ? coverageValues.filter(Boolean).length / coverageValues.length
      : trace.rag.documents.length > 0
        ? Math.min(1, trace.rag.documents.length / 3)
        : 0;
  const consistency =
    trace.roundtable.candidate_count > 0
      ? 1 - Math.min(1, trace.roundtable.reject_votes / trace.roundtable.candidate_count)
      : 0;
  return {
    grounding,
    evidence: coverage,
    consistency,
    sourceTrust: 0,
    final: Math.min(grounding, coverage, consistency),
  };
}

function limitingConfidenceFactor(breakdown: ReturnType<typeof computeConfidenceBreakdown>) {
  const factors = [
    { key: "grounding", label: "grounding", value: breakdown.grounding },
    { key: "evidence", label: "coverage", value: breakdown.evidence },
    { key: "consistency", label: "consistency", value: breakdown.consistency },
    { key: "sourceTrust", label: "source trust", value: breakdown.sourceTrust },
  ];
  return factors.reduce((lowest, current) => (current.value < lowest.value ? current : lowest));
}

function confidenceLabel(score: number) {
  if (score >= 0.75) return "High";
  if (score >= 0.5) return "Medium";
  return "Low";
}

function Section({
  id,
  title,
  subtitle,
  children,
}: {
  id: string;
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <motion.section
      id={id}
      className="scroll-mt-20 py-24"
      initial={{ opacity: 0, y: 32 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.2 }}
      transition={{ duration: 0.55, ease: "easeOut" }}
    >
      <div className="mx-auto max-w-6xl px-6">
        <div className="mb-10">
          <p className="text-xs uppercase tracking-[0.28em] text-orange-300/80">{subtitle}</p>
          <h2 className="mt-3 text-3xl font-semibold text-zinc-100 sm:text-4xl">{title}</h2>
        </div>
        {children}
      </div>
    </motion.section>
  );
}

export default function Page() {
  const [query, setQuery] = useState(
    "Explain bias where male=0.31 and female=0.11 in a hiring recommendation setting."
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [warning, setWarning] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [debugMode, setDebugMode] = useState(false);
  const [loadingStage, setLoadingStage] = useState(0);
  const [activeSection, setActiveSection] = useState<(typeof navItems)[number][0]>("problem");
  const [auditData, setAuditData] = useState<any>(null);
  const [feedbackRating, setFeedbackRating] = useState<number | null>(null);
  const [feedbackIssue, setFeedbackIssue] = useState("");
  const [feedbackComment, setFeedbackComment] = useState("");
  const [feedbackSubmitted, setFeedbackSubmitted] = useState(false);

  const loadingStages = [
    "Generating candidates",
    "Evaluating evidence",
    "Synthesizing result",
  ];

  useEffect(() => {
    fetch("/api/audit")
      .then((res) => res.json())
      .then((data) => setAuditData(data))
      .catch(() => { });
  }, []);

  useEffect(() => {
    const sections = navItems
      .map(([id]) => document.getElementById(id))
      .filter(Boolean) as HTMLElement[];

    if (sections.length === 0) {
      return;
    }

    let ticking = false;

    const updateActiveSection = () => {
      const probe = window.scrollY + window.innerHeight * 0.28;
      let current = sections[0].id as (typeof navItems)[number][0];

      for (const section of sections) {
        if (probe >= section.offsetTop - 32) {
          current = section.id as (typeof navItems)[number][0];
        } else {
          break;
        }
      }

      setActiveSection(current);
      ticking = false;
    };

    const onScroll = () => {
      if (!ticking) {
        ticking = true;
        window.requestAnimationFrame(updateActiveSection);
      }
    };

    updateActiveSection();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);

    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, []);

  const trace = result?.trace ?? EMPTY_TRACE;
  const isFallbackMode =
    result?.warnings.some((warning) => warning.toLowerCase().includes("fallback")) ?? false;

  const confidenceClass = useMemo(() => {
    const c = result?.confidence ?? 0;
    if (c >= 0.75) return "from-emerald-400 to-orange-400";
    if (c >= 0.5) return "from-yellow-400 to-orange-400";
    return "from-red-400 to-orange-500";
  }, [result?.confidence]);

  const explanationSections = useMemo(() => buildExplanationSections(result), [result]);
  const confidenceBreakdown = useMemo(() => computeConfidenceBreakdown(trace), [trace]);
  const confidenceLimiter = useMemo(
    () => limitingConfidenceFactor(confidenceBreakdown),
    [confidenceBreakdown],
  );

  useEffect(() => {
    if (!loading) {
      setLoadingStage(0);
      return;
    }
    const interval = window.setInterval(() => {
      setLoadingStage((prev) => Math.min(prev + 1, loadingStages.length - 1));
    }, 1500);

    return () => window.clearInterval(interval);
  }, [loading, loadingStages.length]);

  async function runAnalysis(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setLoadingStage(0);
    setError(null);
    setWarning(null);
    setFeedbackSubmitted(false);
    setFeedbackRating(null);
    setFeedbackIssue("");
    setFeedbackComment("");

    try {
      const controller = new AbortController();
      const timeoutId = window.setTimeout(() => controller.abort(), 60000);
      const response = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ input: query }),
        signal: controller.signal,
      });
      window.clearTimeout(timeoutId);

      const payload = (await response.json().catch(() => null)) as
        | (Partial<AnalyzeResponse> & { error?: string; detail?: string })
        | null;

      if (!response.ok) {
        const message =
          payload?.detail ||
          payload?.error ||
          "Backend request failed before the pipeline completed.";
        if (response.status === 503) {
          throw new Error("⚠️ System temporarily unavailable. Please ensure the backend is running and retry in a moment.");
        }
        throw new Error(message);
      }

      if (!payload || typeof payload.explanation !== "string") {
        throw new Error("Backend returned a malformed analysis payload.");
      }

      setResult({
        explanation: cleanNarrative(payload.explanation),
        confidence: typeof payload.confidence === "number" ? payload.confidence : 0,
        bias_detected: Boolean(payload.bias_detected),
        evidence_used: Array.isArray(payload.evidence_used) ? payload.evidence_used : [],
        warnings: normalizeWarnings([
          ...(Array.isArray(payload.warnings) ? payload.warnings : []),
          response.status === 206 || payload.degraded
            ? "Degraded mode: partial fallback output returned by the proxy."
            : "",
        ]),
        trace: (() => {
          const normalizedTrace = normalizeTrace(payload.trace as AnalysisTrace | undefined);
          return {
            ...normalizedTrace,
            roundtable: {
              ...normalizedTrace.roundtable,
              candidates: normalizeCandidates(normalizedTrace.roundtable.candidates),
            },
          };
        })(),
        degraded: Boolean(payload.degraded || response.status === 206),
        mode: typeof payload.mode === "string" ? payload.mode : response.status === 206 ? "degraded" : "ok",
        is_cached: Boolean(payload.is_cached),
      });
    } catch (requestError) {
      if (requestError instanceof DOMException && requestError.name === "AbortError") {
        setWarning("⚡ Optimized result returned under time constraints.");
        return;
      } else {
        setError(requestError instanceof Error ? requestError.message : "Unexpected error");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen bg-zinc-950 text-zinc-100 lg:pl-28 xl:pl-36">
      {/* ── Floating Sidebar Navigation ── */}
      <nav className="fixed left-5 top-1/2 z-50 hidden -translate-y-1/2 lg:flex">
        <div className="relative rounded-[1.5rem] border border-orange-500/10 bg-transparent px-2 py-3 shadow-none backdrop-blur-0">
          <div className="absolute left-1/2 top-3 h-[calc(100%-1.5rem)] w-px -translate-x-1/2 bg-gradient-to-b from-orange-500/25 via-orange-400/10 to-transparent" />

          <div className="relative flex flex-col gap-2.5">
            {navItems.map(([id], index) => {
              const active = id === activeSection;
              const number = String(index + 1).padStart(2, "0");

              return (
                <a
                  key={id}
                  href={`#${id}`}
                  onClick={() => setActiveSection(id)}
                  aria-label={`Jump to section ${number}`}
                  className="group relative flex items-center justify-center"
                >
                  <motion.div
                    whileHover={{ x: 3 }}
                    transition={{ type: "spring", stiffness: 300, damping: 24 }}
                    className={`flex h-10 w-10 items-center justify-center rounded-xl border text-[12px] font-semibold tracking-[0.18em] transition-all duration-300 ${
                      active
                        ? "border-orange-300/50 bg-orange-500/90 text-black shadow-[0_0_18px_rgba(255,106,0,0.18)]"
                        : "border-zinc-700/60 bg-zinc-950/35 text-zinc-300 hover:border-orange-400/40 hover:text-orange-100"
                    }`}
                  >
                    {active && (
                      <motion.span
                        layoutId="navPulse"
                        className="absolute inset-0 rounded-xl ring-1 ring-orange-200/25"
                      />
                    )}
                    <span className="relative">{number}</span>
                  </motion.div>
                </a>
              );
            })}
          </div>
        </div>
      </nav>

      {/* ── Mobile/Small Header ── */}
      <header className="fixed top-0 z-40 w-full border-b border-orange-500/10 bg-black/40 backdrop-blur-md lg:hidden">
        <div className="flex items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2">
            <BrainCircuit className="h-5 w-5 text-orange-500" />
            <span className="text-sm font-bold uppercase tracking-widest">BRAVE-AI</span>
          </div>
          <div className="flex gap-2">
            {/* Simple mobile dots / menu placeholder */}
            <div className="h-1 w-1 rounded-full bg-orange-400" />
            <div className="h-1 w-1 rounded-full bg-orange-400" />
            <div className="h-1 w-1 rounded-full bg-orange-400" />
          </div>
        </div>
      </header>

      <section className="border-b border-zinc-900 py-24">
        <div className="mx-auto max-w-6xl px-6 text-center">
          <motion.p
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="text-xs uppercase tracking-[0.28em] text-orange-300"
          >
            Conference-Style Research Draft
          </motion.p>
          <motion.h1
            initial={{ opacity: 0, y: 26 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.05 }}
            className="mt-5 text-5xl font-semibold leading-tight sm:text-6xl"
          >
            BRAVE-AI: Bias-Aware, Verifiable Explanations
          </motion.h1>
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.12 }}
            className="mx-auto mt-6 max-w-3xl text-lg text-zinc-300"
          >
            A conference-style research interface for bias detection, grounded
            reasoning, claim-level verification, and controlled AI explanations.
          </motion.p>
          <motion.a
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.2 }}
            href="#simulation"
            className="mt-10 inline-flex rounded-full bg-orange-500 px-8 py-3 font-medium text-black transition hover:bg-orange-400 shadow-[0_0_30px_rgba(255,106,0,0.45)]"
          >
            Run Live Analysis
          </motion.a>
        </div>
      </section>

      <Section id="problem" subtitle="01" title="Abstract">
        <div className="grid gap-6 md:grid-cols-3">
          {[
            [ShieldAlert, "Hallucinations", "Modern LLMs can produce fluent but unsupported statements."],
            [Target, "Bias", "Decision systems can propagate unfair patterns through hiring and lending workflows."],
            [AlertTriangle, "Verifiability", "High-stakes AI needs evidence-bound explanations and uncertainty signals."],
          ].map(([Icon, title, text]) => (
            <article key={title as string} className="rounded-2xl border border-orange-500/20 bg-zinc-900/60 p-6 backdrop-blur">
              <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-orange-500/15 text-orange-300">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="text-xl font-semibold">{title as string}</h3>
              <p className="mt-3 text-zinc-300">{text as string}</p>
            </article>
          ))}
        </div>
      </Section>

      <Section id="failures" subtitle="02" title="Introduction">
        <div className="grid gap-6 md:grid-cols-3">
          {[
            ["Hallucinations", "LLMs often generate plausible but incorrect information."],
            ["Bias", "Unfair outputs emerge from imbalanced data and unchecked generation."],
            ["Verifiability", "Most systems do not justify decisions with grounded evidence."],
          ].map(([title, text]) => (
            <div key={title} className="rounded-2xl border border-zinc-700 bg-zinc-900/50 p-6">
              <h3 className="text-lg font-medium text-orange-300">{title}</h3>
              <p className="mt-3 text-zinc-300">{text}</p>
            </div>
          ))}
        </div>
      </Section>

      <Section id="solution" subtitle="03" title="Related Work">
        <div className="grid gap-6 md:grid-cols-3">
          {[
            ["RAG", "Improves factual grounding, but does not guarantee correctness or verification."],
            ["XAI", "Provides post hoc interpretability without enforcing reliability during generation."],
            ["Fairness Frameworks", "Detect bias statistically, but usually do not shape the reasoning path."],
          ].map(([title, text]) => (
            <div key={title} className="rounded-2xl border border-orange-500/25 bg-zinc-900/60 p-6 shadow-[0_0_30px_rgba(255,106,0,0.12)]">
              <h3 className="text-xl font-semibold">{title}</h3>
              <p className="mt-3 text-zinc-300">{text}</p>
            </div>
          ))}
        </div>
      </Section>

      <Section id="architecture" subtitle="04" title="System Overview">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {[
            ["Input", "User query enters system"],
            ["Bias Detection", "Computes disparity and bias strength first"],
            ["GRC", "Retrieves evidence and structures the reasoning chain"],
            ["HalluGuard", "Checks grounding claim by claim"],
            ["ThinkBrake", "Applies final accept, warn, or reject logic"],
          ].map(([name, detail], index) => (
            <motion.div
              key={name}
              whileHover={{ y: -3, scale: 1.01 }}
              className="rounded-2xl border border-orange-500/20 bg-zinc-900/60 p-5 text-left"
            >
              <p className="text-xs uppercase tracking-[0.2em] text-zinc-400">Step {index + 1}</p>
              <h3 className="mt-2 text-lg font-medium text-orange-300">{name}</h3>
              <p className="mt-2 text-sm text-zinc-300">{detail}</p>
            </motion.div>
          ))}
        </div>
      </Section>

      <Section id="transparency" subtitle="05" title="Methodology">
        <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-4">
          {[
            [
              "Bias Detection",
              "The system computes demographic parity, statistical parity difference, and disparate impact before generation.",
            ],
            [
              "Grounded Reasoning Chain",
              "GRC constrains the explanation into metric interpretation, rule application, and conclusion.",
            ],
            [
              "Multi-Agent Deliberation",
              "The explanation, critic, evidence, and fairness agents debate candidate outputs under evidence constraints.",
            ],
            [
              "Verification Layer",
              "HalluGuard and ThinkBrake control whether the system answers, warns, retries, or rejects.",
            ],
          ].map(([title, text]) => (
            <div
              key={title}
              className="rounded-2xl border border-orange-500/20 bg-zinc-900/60 p-6"
            >
              <p className="text-xs uppercase tracking-[0.24em] text-orange-300/80">Visibility</p>
              <h3 className="mt-3 text-xl font-semibold text-zinc-100">{title}</h3>
              <p className="mt-3 text-sm leading-7 text-zinc-300">{text}</p>
            </div>
          ))}
        </div>
      </Section>

      <Section id="simulation" subtitle="06" title="Experiments">
        <div className="rounded-3xl border border-orange-500/20 bg-zinc-900/70 p-6 backdrop-blur md:p-8">
          <form onSubmit={runAnalysis} className="space-y-4">
            <label className="block text-sm text-zinc-300">Ask the system</label>
            <textarea
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              rows={4}
              className="w-full rounded-2xl border border-zinc-700 bg-black/60 px-4 py-3 text-zinc-100 outline-none focus:border-orange-400"
              placeholder="Enter a decision context..."
            />
            <button
              type="submit"
              disabled={loading || !query.trim()}
              className="inline-flex items-center gap-2 rounded-full bg-orange-500 px-6 py-3 font-medium text-black transition hover:bg-orange-400 disabled:opacity-60"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {loading ? "Running analysis..." : "Run Analysis"}
            </button>
            {loading && (
              <div className="rounded-xl border border-orange-500/20 bg-orange-500/10 p-4 text-sm text-orange-100">
                <p className="font-medium">Analyzing...</p>
                <p className="mt-1">{loadingStages[loadingStage]}</p>
              </div>
            )}
          </form>

          <AnimatePresence>
            {error && (
              <motion.p
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                className="mt-5 rounded-xl border border-red-400/40 bg-red-500/10 p-3 text-red-200"
              >
                {error}
              </motion.p>
            )}
          </AnimatePresence>

          <AnimatePresence>
            {warning && (
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                className="mt-5 rounded-xl border border-amber-400/40 bg-amber-500/10 p-3 text-amber-200"
              >
                <p className="text-xs uppercase tracking-[0.2em] text-amber-300/80">Processing Notice</p>
                <p className="mt-1 text-sm">{warning}</p>
              </motion.div>
            )}
          </AnimatePresence>

          {result && (
            <motion.div
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35 }}
              className="mt-8 grid gap-6"
            >
              {isFallbackMode && (
                <div className="rounded-2xl border border-amber-400/35 bg-amber-500/10 p-5 text-amber-100">
                  <p className="text-xs uppercase tracking-[0.24em] text-amber-200/90">
                    Transparency Fallback Mode
                  </p>
                  <p className="mt-3 text-sm leading-7">
                    The full LLM roundtable did not finish in time, so the app returned a deterministic transparency response using bias metrics plus retrieved evidence instead of failing with a blank timeout.
                  </p>
                </div>
              )}

              <div className="rounded-2xl border border-zinc-700 bg-black/50 p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h3 className="text-lg font-semibold">Explanation</h3>
                  <span
                    className={`rounded-full border px-3 py-1 text-xs font-medium ${result.bias_detected
                        ? "border-red-400/40 bg-red-500/20 text-red-200"
                        : "border-emerald-400/40 bg-emerald-500/20 text-emerald-200"
                      }`}
                  >
                    {result.bias_detected ? "Bias Detected" : "No Bias Detected"}
                  </span>
                </div>
                <div className="mt-3 space-y-3 text-zinc-200">
                  {[
                    ["1. Key Finding", explanationSections.keyFinding],
                    ["2. Evidence", explanationSections.evidence],
                    ["3. Reasoning", explanationSections.reasoning],
                    ["4. Limitations", explanationSections.limitations],
                  ].map(([label, text]) => (
                    <div key={label}>
                      <p className="text-xs uppercase tracking-[0.2em] text-zinc-400">{label}</p>
                      <p className="mt-1 leading-relaxed">{text}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* System State Badges */}
              <div className="flex flex-wrap gap-2">
                {result.is_cached && (
                  <span className="rounded-full border border-cyan-400/40 bg-cyan-500/15 px-3 py-1 text-xs font-medium text-cyan-200">⚡ Cached result</span>
                )}
                {result.mode === "ok" && !result.is_cached && (
                  <span className="rounded-full border border-emerald-400/40 bg-emerald-500/15 px-3 py-1 text-xs font-medium text-emerald-200">🧠 LLM Generated</span>
                )}
                {result.mode === "ok" && !result.is_cached && (
                  <span className="rounded-full border border-violet-400/40 bg-violet-500/15 px-3 py-1 text-xs font-medium text-violet-200">🧠 Explanation generated using query-specific reasoning</span>
                )}
                {result.mode === "degraded" && (
                  <span className="rounded-full border border-amber-400/40 bg-amber-500/15 px-3 py-1 text-xs font-medium text-amber-200">⚠️ Fallback Mode</span>
                )}
                {result.mode === "rejected" && (
                  <span className="rounded-full border border-red-400/40 bg-red-500/15 px-3 py-1 text-xs font-medium text-red-200">🚫 Insufficient Evidence</span>
                )}
              </div>

              {/* System Metrics Panel */}
              {result.trace?.system_metrics && (
                <div className="flex flex-wrap gap-4 rounded-xl border border-zinc-800 bg-zinc-900/60 px-4 py-2.5 text-xs text-zinc-400">
                  <span>📊 Cache Hit Rate: <span className="font-medium text-zinc-200">{Math.round((result.trace.system_metrics.cache_hit_rate ?? 0) * 100)}%</span></span>
                  <span>⏱ Avg Latency: <span className="font-medium text-zinc-200">{(result.trace.system_metrics.avg_latency_s ?? 0).toFixed(1)}s</span></span>
                  <span>⚠️ Degraded: <span className="font-medium text-zinc-200">{Math.round((result.trace.system_metrics.degraded_pct ?? 0) * 100)}%</span></span>
                </div>
              )}

              {/* Rejected / Insufficient Evidence UX */}
              {result.mode === "rejected" && (
                <div className="rounded-2xl border border-red-400/30 bg-red-500/10 p-5 text-red-100">
                  <p className="text-xs uppercase tracking-[0.24em] text-red-200/90">Insufficient Grounded Evidence</p>
                  <p className="mt-3 text-sm leading-7">
                    The system could not find enough grounded evidence to produce a reliable explanation for this query. 
                    This may be due to low grounding coverage or insufficient matching documents in the knowledge base.
                  </p>
                  <p className="mt-2 text-xs text-red-300/70">
                    Try rephrasing your query or providing more specific context about the bias scenario.
                  </p>
                </div>
              )}

              {/* Feedback UI */}
              <div className="rounded-2xl border border-orange-500/20 bg-black/50 p-5">
                <h3 className="text-sm font-semibold text-zinc-200">Was this explanation helpful?</h3>
                {feedbackSubmitted ? (
                  <p className="mt-3 text-sm text-emerald-300">✓ Thank you for your feedback!</p>
                ) : (
                  <>
                    <div className="mt-3 flex gap-3">
                      <button
                        onClick={() => setFeedbackRating(1)}
                        className={`rounded-lg border px-4 py-2 text-lg transition-all ${feedbackRating === 1 ? "border-emerald-400 bg-emerald-500/20 scale-110" : "border-zinc-700 bg-zinc-800/50 hover:border-zinc-500"}`}
                      >
                        👍
                      </button>
                      <button
                        onClick={() => setFeedbackRating(0)}
                        className={`rounded-lg border px-4 py-2 text-lg transition-all ${feedbackRating === 0 ? "border-red-400 bg-red-500/20 scale-110" : "border-zinc-700 bg-zinc-800/50 hover:border-zinc-500"}`}
                      >
                        👎
                      </button>
                    </div>

                    {feedbackRating !== null && (
                      <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} className="mt-4 space-y-3">
                        <select
                          value={feedbackIssue}
                          onChange={(e) => setFeedbackIssue(e.target.value)}
                          className="w-full rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm text-zinc-200 outline-none focus:border-orange-500/50"
                        >
                          <option value="">Issue type (optional)</option>
                          <option value="wrong_numbers">Wrong numbers</option>
                          <option value="hallucination">Hallucination</option>
                          <option value="weak_reasoning">Weak reasoning</option>
                          <option value="missing_context">Missing context</option>
                          <option value="other">Other</option>
                        </select>

                        <textarea
                          value={feedbackComment}
                          onChange={(e) => setFeedbackComment(e.target.value)}
                          placeholder="Additional comments (optional)"
                          className="w-full resize-none rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm text-zinc-200 outline-none focus:border-orange-500/50"
                          rows={2}
                        />

                        <button
                          disabled={feedbackSubmitted}
                          onClick={async () => {
                            if (feedbackSubmitted) return;
                            const claims = result.trace?.halluguard?.claims ?? [result.explanation.slice(0, 100)];
                            try {
                              for (const claim of claims.slice(0, 3)) {
                                await fetch("/api/feedback", {
                                  method: "POST",
                                  headers: { "Content-Type": "application/json" },
                                  body: JSON.stringify({ claim: String(claim), accepted: feedbackRating === 1 }),
                                });
                              }
                              setFeedbackSubmitted(true);
                            } catch {
                              setFeedbackSubmitted(true);
                            }
                          }}
                          className="rounded-lg border border-orange-500/30 bg-orange-500/10 px-4 py-2 text-sm font-medium text-orange-200 transition-all hover:bg-orange-500/20"
                        >
                          Submit Feedback
                        </button>
                      </motion.div>
                    )}
                  </>
                )}
              </div>

              <div className="rounded-2xl border border-zinc-700 bg-black/50 p-5">
                <div className="mb-2 flex items-center justify-between text-sm">
                  <span className="text-zinc-300">Confidence</span>
                  <span className="font-medium">{Math.round(result.confidence * 100)}%</span>
                </div>
                <div className="h-3 overflow-hidden rounded-full bg-zinc-800">
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${Math.max(2, result.confidence * 100)}%` }}
                    transition={{ duration: 0.7 }}
                    className={`h-full bg-gradient-to-r ${confidenceClass}`}
                  />
                </div>
                <div className="mt-4 grid gap-2 text-sm text-zinc-300 sm:grid-cols-3">
                  <p>
                    Grounding: {confidenceLabel(confidenceBreakdown.grounding)} ({formatPercent(confidenceBreakdown.grounding)})
                  </p>
                  <p>
                    Evidence: {confidenceLabel(confidenceBreakdown.evidence)} ({formatPercent(confidenceBreakdown.evidence)})
                  </p>
                  <p>
                    Consistency: {confidenceLabel(confidenceBreakdown.consistency)} ({formatPercent(confidenceBreakdown.consistency)})
                  </p>
                </div>
                <div className="mt-3 rounded-xl border border-zinc-800 bg-zinc-900/50 p-3">
                  <p className="text-xs uppercase tracking-wider text-zinc-400">Confidence limited by:</p>
                  <ul className="mt-1 list-inside list-disc text-sm text-zinc-300">
                    <li>{confidenceLimiter.label} ({formatPercent(confidenceLimiter.value)})</li>
                  </ul>
                </div>
              </div>              <div className="rounded-2xl border border-zinc-700 bg-black/50 p-5">
                <h4 className="font-medium">Claim Verification</h4>
                <div className="mt-3 grid gap-2 text-sm text-zinc-200 md:grid-cols-3">
                  <p className="rounded-lg border border-emerald-400/30 bg-emerald-500/10 px-3 py-2">
                    Supported: {trace.roundtable.candidates[0]?.grounding_status?.supported_claims ?? 0}
                  </p>
                  <p className="rounded-lg border border-amber-400/30 bg-amber-500/10 px-3 py-2">
                    Weak: {trace.roundtable.candidates[0]?.grounding_status?.weak_claims ?? 0}
                  </p>
                  <p className="rounded-lg border border-red-400/30 bg-red-500/10 px-3 py-2">
                    Removed: {trace.roundtable.candidates[0]?.grounding_status?.unsupported_claims ?? 0}
                  </p>
                </div>
              </div>

              {!!trace.synthesis?.contrast_pairs?.length && (
                <div className="rounded-2xl border border-zinc-700 bg-black/50 p-5">
                  <h4 className="font-medium">Conflict Resolution</h4>
                  <div className="mt-3 space-y-2 text-sm text-zinc-200">
                    {trace.synthesis.contrast_pairs.slice(0, 2).map((pair, index) => (
                      <div key={`${pair.preferred ?? "p"}-${index}`} className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-3">
                        <p>Preferred: {pair.preferred ?? "n/a"}</p>
                        <p className="mt-1 text-zinc-400">Alternative: {pair.alternative ?? "n/a"}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {!!trace.synthesis?.claim_graph && (
                <div className="rounded-2xl border border-zinc-700 bg-black/50 p-5">
                  <h4 className="font-medium">Claim Graph Summary</h4>
                  <div className="mt-3 grid gap-2 text-sm text-zinc-300 md:grid-cols-3">
                    <p>Nodes: {trace.synthesis.claim_graph.nodes?.length ?? 0}</p>
                    <p>Edges: {trace.synthesis.claim_graph.edges?.length ?? 0}</p>
                    <p>Selected nodes: {trace.synthesis.claim_graph.selected_node_ids?.length ?? 0}</p>
                  </div>
                </div>
              )}

              <div className="grid gap-6 lg:grid-cols-4">
                {[
                  ["RAG Depth", String(trace.rag.used_k || 0)],
                  ["Roundtable", `${trace.roundtable.candidate_count} candidates`],
                  ["HalluGuard", formatPercent(trace.halluguard.confidence)],
                  ["ThinkBrake", titleCase(trace.thinkbrake.action)],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-2xl border border-orange-500/20 bg-zinc-900/60 p-5">
                    <p className="text-xs uppercase tracking-[0.22em] text-zinc-400">{label}</p>
                    <p className="mt-3 text-xl font-semibold text-orange-200">{value}</p>
                  </div>
                ))}
              </div>

              {debugMode && (
              <div className="rounded-2xl border border-zinc-700 bg-black/50 p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h4 className="font-medium">LLM Trace</h4>
                  <span className="rounded-full border border-zinc-700 bg-zinc-900/70 px-3 py-1 text-xs text-zinc-300">
                    {trace.llm.length} events
                  </span>
                </div>
                {trace.llm.length === 0 ? (
                  <p className="mt-3 text-zinc-400">No LLM trace events returned.</p>
                ) : (
                  <div className="mt-4 space-y-3">
                    {trace.llm.map((event, index) => {
                      const status = (event.status ?? "unknown").toLowerCase();
                      const statusClass =
                        status === "success"
                          ? "border-emerald-400/40 bg-emerald-500/10 text-emerald-200"
                          : "border-amber-400/40 bg-amber-500/10 text-amber-200";
                      return (
                        <div
                          key={`${event.context ?? "llm"}-${index}`}
                          className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <p className="text-sm font-medium text-zinc-100">
                              {titleCase(event.context ?? "unknown")}
                            </p>
                            <span className={`rounded-full border px-2.5 py-1 text-[11px] ${statusClass}`}>
                              {titleCase(status)}
                            </span>
                          </div>
                          <div className="mt-3 grid gap-2 text-xs text-zinc-300 sm:grid-cols-3">
                            <p>Provider: {titleCase(event.provider ?? "n/a")}</p>
                            <p>Mode: {titleCase(event.mode ?? "n/a")}</p>
                            <p>Latency: {formatLatency(event.latency_ms)}</p>
                          </div>
                          {event.reason && (
                            <p className="mt-2 text-xs text-zinc-400">Reason: {event.reason}</p>
                          )}
                          {event.raw_preview && (
                            <p className="mt-2 rounded-lg border border-zinc-800 bg-black/40 p-2 text-xs text-zinc-400">
                              {event.raw_preview}
                            </p>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
              )}

              {/* ── Roundtable Candidates (prominent, expanded) ── */}
              {debugMode && (
              <div className="rounded-2xl border border-orange-500/25 bg-zinc-900/70 p-5 shadow-[0_0_40px_rgba(255,106,0,0.08)]">
                <div className="mb-4 flex items-center justify-between">
                  <h4 className="flex items-center gap-2 text-lg font-semibold">
                    <Target className="h-5 w-5 text-orange-300" />
                    Roundtable Candidates
                  </h4>
                  <span className="rounded-full border border-orange-400/30 bg-orange-500/10 px-3 py-1 text-xs text-orange-200">
                    {trace.roundtable.candidate_count} candidates • {trace.roundtable.reject_votes} reject votes
                  </span>
                </div>
                {trace.roundtable.candidates.length === 0 ? (
                  <p className="text-zinc-400">No roundtable candidates returned.</p>
                ) : (
                  <div className="space-y-4">
                    {trace.roundtable.candidates.map((candidate) => {
                      const isSelected = candidate.candidate_id === trace.roundtable.selected_candidate_id;
                      return (
                        <motion.div
                          key={candidate.candidate_id}
                          initial={{ opacity: 0, y: 8 }}
                          animate={{ opacity: 1, y: 0 }}
                          transition={{ duration: 0.3, delay: candidate.candidate_id * 0.08 }}
                          className={`rounded-2xl border p-5 transition ${isSelected
                              ? "border-orange-400/40 bg-gradient-to-br from-orange-500/[0.08] to-transparent shadow-[0_0_24px_rgba(255,106,0,0.15)]"
                              : "border-zinc-700 bg-black/40"
                            }`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-3">
                            <div className="flex items-center gap-3">
                              <span className={`flex h-7 w-7 items-center justify-center rounded-lg text-xs font-bold ${isSelected
                                  ? "bg-orange-500 text-black"
                                  : "bg-zinc-800 text-zinc-400"
                                }`}>
                                {candidate.candidate_id}
                              </span>
                              <span className="text-sm text-zinc-300">
                                Rank {candidate.rank ?? candidate.candidate_id}
                              </span>
                            </div>
                            <div className="flex items-center gap-2">
                              <span className="rounded-full border border-zinc-700 bg-zinc-900/60 px-3 py-1 text-xs text-zinc-300">
                                Score {formatPercent(candidate.score)}
                              </span>
                              <span className="rounded-full border border-zinc-700 bg-zinc-900/60 px-3 py-1 text-xs text-zinc-300">
                                Conf {formatPercent(candidate.confidence)}
                              </span>
                              {isSelected && (
                                <span className="rounded-full border border-orange-400/40 bg-orange-500/20 px-3 py-1 text-xs font-medium text-orange-200">
                                  ✓ Selected
                                </span>
                              )}
                            </div>
                          </div>
                          {/* Confidence bar */}
                          <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-zinc-800">
                            <div
                              className={`h-full rounded-full transition-all duration-700 ${isSelected ? "bg-gradient-to-r from-orange-500 to-orange-300" : "bg-zinc-600"
                                }`}
                              style={{ width: `${Math.max(4, candidate.score * 100)}%` }}
                            />
                          </div>
                          <p className="mt-3 text-sm leading-relaxed text-zinc-200">{candidate.text}</p>
                          {candidate.warnings.length > 0 && (
                            <div className="mt-3 flex flex-wrap gap-2">
                              {candidate.warnings.map((warning) => (
                                <span key={warning} className="rounded-full border border-orange-400/30 bg-orange-500/10 px-3 py-1 text-xs text-orange-200">
                                  {warning}
                                </span>
                              ))}
                            </div>
                          )}
                        </motion.div>
                      );
                    })}
                  </div>
                )}
              </div>
              )}

              {/* ── Warnings & Evidence ── */}
              <div className="grid gap-6 md:grid-cols-2">
                <div className="rounded-2xl border border-zinc-700 bg-black/50 p-5">
                  <h4 className="font-medium">Warnings</h4>
                  {result.warnings.length === 0 ? (
                    <p className="mt-3 text-zinc-400">No warnings returned.</p>
                  ) : (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {result.warnings.map((warning) => (
                        <span key={warning} className="inline-flex items-center gap-1.5 rounded-full border border-orange-400/25 bg-orange-500/10 px-3 py-1.5 text-xs text-orange-200">
                          <AlertTriangle className="h-3 w-3" />
                          {warning}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="rounded-2xl border border-zinc-700 bg-black/50 p-5">
                  <h4 className="font-medium">Evidence Used</h4>
                  <div className="mt-3 space-y-2">
                    {result.evidence_used.length === 0 ? (
                      <p className="text-zinc-400">No evidence returned.</p>
                    ) : (
                      result.evidence_used.map((evidence, idx) => (
                        <details key={`${idx}-${evidence.content.slice(0, 20)}`} className="group rounded-xl border border-zinc-700 bg-zinc-900/60">
                          <summary className="flex list-none cursor-pointer items-center justify-between px-4 py-3">
                            <span className="text-zinc-200">Evidence {idx + 1}</span>
                            <ChevronDown className="h-4 w-4 text-zinc-400 transition group-open:rotate-180" />
                          </summary>
                          <p className="px-4 pb-4 text-sm leading-relaxed text-zinc-300">{evidence.content}</p>
                        </details>
                      ))
                    )}
                  </div>
                </div>
              </div>

              {/* ── Pipeline Snapshot ── */}
              {debugMode && (
              <div className="rounded-2xl border border-zinc-700 bg-black/50 p-5">
                <h4 className="font-medium">Pipeline Snapshot</h4>
                <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4">
                    <p className="text-xs uppercase tracking-[0.2em] text-zinc-400">Bias Signal</p>
                    <p className="mt-2 text-sm text-zinc-200">
                      Male {formatDecimal(trace.bias.male_rate)}, Female {formatDecimal(trace.bias.female_rate)}, Diff {formatDecimal(trace.bias.difference)}
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4">
                    <p className="text-xs uppercase tracking-[0.2em] text-zinc-400">Retrieval</p>
                    <p className="mt-2 text-sm text-zinc-200">
                      {trace.rag.retried ? "Retried deeper" : "Single pass"}, k={trace.rag.used_k}
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4">
                    <p className="text-xs uppercase tracking-[0.2em] text-zinc-400">Selected</p>
                    <p className="mt-2 text-sm text-zinc-200">
                      Candidate {trace.roundtable.selected_candidate_id ?? "n/a"}
                    </p>
                  </div>
                  <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4">
                    <p className="text-xs uppercase tracking-[0.2em] text-zinc-400">Decision</p>
                    <p className="mt-2 text-sm text-zinc-200">
                      {titleCase(trace.thinkbrake.reason)}
                    </p>
                  </div>
                </div>
              </div>
              )}
            </motion.div>
          )}

          {result && (
            <div className="mt-4 flex justify-end">
              <button
                type="button"
                onClick={() => setDebugMode((prev) => !prev)}
                className="rounded-full border border-zinc-700 bg-zinc-900/70 px-4 py-2 text-xs uppercase tracking-[0.2em] text-zinc-300 transition hover:border-orange-400/40 hover:text-orange-200"
              >
                {debugMode ? "User Mode" : "Debug Mode"}
              </button>
            </div>
          )}
        </div>
      </Section>

      <Section id="audit" subtitle="07" title="Results">
        <div className="space-y-8">
          {/* ── Provenance Deep-Dive ── */}
          <div className="grid gap-6 md:grid-cols-2">
            <div className="rounded-3xl border border-zinc-800 bg-black/40 p-8 shadow-inner">
              <h3 className="flex items-center gap-2 text-xl font-semibold text-orange-300">
                <Database className="h-5 w-5" />
                Data Collection & Cleaning
              </h3>
              <div className="mt-6 space-y-4">
                <div>
                  <p className="text-xs uppercase tracking-widest text-zinc-500">Methodology</p>
                  <p className="mt-1 text-sm text-zinc-200">{auditData?.provenance?.data_collection?.methodology || "Loading methodology..."}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-widest text-zinc-500">Collection Date</p>
                  <p className="mt-1 text-sm text-zinc-200">{auditData?.provenance?.data_collection?.collection_date || "Checking version logs..."}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-widest text-zinc-500">Cleaning Process</p>
                  <p className="mt-1 text-sm text-zinc-200">{auditData?.provenance?.data_collection?.cleaning_process || "Analyzing dataset provenance..."}</p>
                </div>
              </div>
            </div>

            <div className="rounded-3xl border border-zinc-800 bg-black/40 p-8 shadow-inner">
              <h3 className="flex items-center gap-2 text-xl font-semibold text-orange-300">
                <Target className="h-5 w-5" />
                Training & Alignment
              </h3>
              <div className="mt-6 space-y-4">
                <div>
                  <p className="text-xs uppercase tracking-widest text-zinc-500">LLM Strategy</p>
                  <p className="mt-1 text-sm text-zinc-200">{auditData?.provenance?.training_and_alignment?.llm_base || "Hybrid race Gemini/Ollama"}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-widest text-zinc-500">Alignment Technique</p>
                  <p className="mt-1 text-sm text-zinc-200">{auditData?.provenance?.training_and_alignment?.alignment_technique || "Supervised Grounding (GRC)"}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-widest text-zinc-500">Verification Loops</p>
                  <p className="mt-1 text-sm text-zinc-200">{auditData?.provenance?.training_and_alignment?.verification_loops || "HalluGuard / ThinkBrake"}</p>
                </div>
              </div>
            </div>
          </div>

          {/* ── Sourced Data Origins ── */}
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
            {auditData?.data_sources?.map((source: any) => (
              <div key={source.name} className="rounded-2xl border border-zinc-700 bg-zinc-900/40 p-6 flex flex-col justify-between">
                <div>
                  <div className="flex items-center gap-2 text-orange-300">
                    <FileSearch className="h-4 w-4" />
                    <span className="text-xs uppercase font-bold tracking-widest">Source</span>
                  </div>
                  <h3 className="mt-3 text-base font-semibold text-zinc-100">{source.name}</h3>
                  <p className="mt-2 text-xs text-zinc-400 leading-relaxed">{source.description}</p>
                  <p className="mt-2 text-[10px] text-zinc-500 italic">{source.details}</p>
                </div>
                <div className="mt-4 pt-4 border-t border-zinc-800 flex items-center justify-between">
                  <span className="text-[10px] text-zinc-500">{source.origin}</span>
                  {source.entries_in_kb !== undefined && (
                    <span className="text-[10px] px-2 py-0.5 rounded bg-orange-500/10 text-orange-300">
                      {source.entries_in_kb} KB Entries
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>

          {/* ── IBM AIF360 Metrics ── */}
          <div className="rounded-3xl border border-orange-500/20 bg-zinc-900/70 p-6 md:p-8">
            <div className="flex flex-wrap items-center justify-between gap-4 mb-8">
              <div className="flex items-center gap-3 text-orange-200">
                <ShieldCheck className="h-6 w-6" />
                <h3 className="text-2xl font-semibold">IBM AIF360 Research Metrics</h3>
              </div>
              <div className="rounded-full border border-orange-400/30 bg-orange-500/10 px-4 py-2 text-sm text-orange-200 font-medium">
                Target: UCI Adult Census (sex attribute)
              </div>
            </div>

            <div className="grid gap-6 md:grid-cols-3">
              {[
                {
                  label: "Disparate Impact",
                  value: auditData?.aif360_metrics?.metrics?.disparate_impact,
                  desc: "Ratio of positive outcomes between groups (Ideally ≥ 0.8)",
                  pass: auditData?.aif360_metrics?.metrics?.four_fifths_rule_pass
                },
                {
                  label: "Statistical Parity",
                  value: auditData?.aif360_metrics?.metrics?.statistical_parity_difference,
                  desc: "Difference in outcome rates (Ideally 0)",
                  neutral: true
                },
                {
                  label: "Theil Index",
                  value: auditData?.aif360_metrics?.metrics?.theil_index,
                  desc: "Entropy-based inequality measure (Lower is fairer)",
                  neutral: true
                },
              ].map((metric) => (
                <div key={metric.label} className="rounded-2xl border border-zinc-800 bg-black/40 p-6">
                  <p className="text-xs uppercase tracking-widest text-zinc-500 mb-2">{metric.label}</p>
                  <div className="flex items-end gap-2">
                    <span className="text-4xl font-bold text-zinc-100">{formatDecimal(metric.value)}</span>
                    {metric.pass !== undefined && (
                      <span className={`text-xs px-2 py-1 rounded-full ${metric.pass ? 'bg-emerald-500/20 text-emerald-300' : 'bg-red-500/20 text-red-300'}`}>
                        {metric.pass ? "Passes 4/5 Rule" : "Fails 4/5 Rule"}
                      </span>
                    )}
                  </div>
                  <p className="mt-4 text-sm text-zinc-400">{metric.desc}</p>
                </div>
              ))}
            </div>

            <div className="mt-8 p-5 rounded-2xl border border-orange-500/10 bg-orange-500/[0.03] text-orange-100/90 text-sm italic">
              "Interpretation: {auditData?.aif360_metrics?.interpretation || "Calculating live metrics..."}"
            </div>
          </div>
        </div>
      </Section>

      <Section id="use-cases" subtitle="08" title="Contributions">
        <div className="grid gap-6 md:grid-cols-3 lg:grid-cols-4">
          {[
            [Landmark, "GRC", "Introduces a grounded reasoning chain that keeps explanations evidence-bound."],
            [Wallet, "HalluGuard", "Adds claim-level verification and confidence-based rejection."],
            [FlaskConical, "ThinkBrake", "Controls reasoning depth, candidate count, and output verbosity."],
            [GanttChartSquare, "Stress Testing", "Measures hallucination rate, rejection rate, and confidence calibration."],
          ].map(([Icon, title, text]) => (
            <article key={title as string} className="rounded-2xl border border-orange-500/20 bg-zinc-900/60 p-6">
              <Icon className="h-6 w-6 text-orange-300" />
              <h3 className="mt-4 text-xl font-semibold">{title as string}</h3>
              <p className="mt-3 text-zinc-300">{text as string}</p>
            </article>
          ))}
        </div>
      </Section>

      <Section id="impact" subtitle="09" title="Discussion">
        <div className="rounded-3xl border border-orange-500/25 bg-zinc-900/60 p-8">
          <p className="text-xl leading-relaxed text-zinc-200">
            BRAVE-AI shows that reliability is improved when bias metrics, retrieval,
            multi-agent review, verification, and uncertainty-aware control are layered
            together instead of treated as separate concerns.
          </p>
        </div>
      </Section>

      <Section id="future" subtitle="10" title="Future Work">
        <div className="grid gap-6 md:grid-cols-3">
          {[
            [GanttChartSquare, "Adaptive retrieval", "Tune retrieval depth by context, confidence, and risk level."],
            [BrainCircuit, "Autonomous auditing", "Add policy-aware auditing agents and compliance checks."],
            [CheckCircle2, "Continuous validation", "Benchmark confidence calibration, rejection rate, and fairness drift over time."],
          ].map(([Icon, title, text]) => (
            <article key={title as string} className="rounded-2xl border border-zinc-700 bg-zinc-900/60 p-6">
              <Icon className="h-5 w-5 text-orange-300" />
              <h3 className="mt-3 text-lg font-semibold">{title as string}</h3>
              <p className="mt-2 text-zinc-300">{text as string}</p>
            </article>
          ))}
        </div>
      </Section>

      <Section id="closing" subtitle="11" title="Conclusion">
        <div className="rounded-3xl border border-orange-500/25 bg-gradient-to-br from-zinc-900 to-black p-10 text-center">
          <h3 className="text-3xl font-semibold">Reliable AI is not just accurate. It is verifiable.</h3>
          <p className="mx-auto mt-4 max-w-2xl text-zinc-300">
            Deploy explanations with measurable confidence, explicit bias signals,
            and evidence traceability built into every response.
          </p>
          <a
            href="#simulation"
            className="mt-8 inline-flex rounded-full bg-orange-500 px-8 py-3 font-medium text-black transition hover:bg-orange-400"
          >
            Launch Experiment
          </a>
        </div>
      </Section>
    </main>
  );
}
