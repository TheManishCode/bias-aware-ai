import { promises as fs } from "fs";
import path from "path";

import { NextRequest, NextResponse } from "next/server";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000/analyze";
const DATASET_BASELINE = {
  male: 0.31,
  female: 0.11,
};

type KnowledgeBaseRecord = {
  id: string;
  type: string;
  category?: string;
  content: string;
  source: string;
  weight?: number;
};

type TraceDocument = {
  type?: string | null;
  source?: string | null;
  content: string;
};

let knowledgeBaseCache: KnowledgeBaseRecord[] | null = null;

function tokenize(text: string) {
  return (text.toLowerCase().match(/[a-z]+/g) ?? []).filter(Boolean);
}

function bucketName(record: KnowledgeBaseRecord) {
  if (record.type === "definition") return "definition";
  if (record.type === "rule") return "rule";
  if (record.type === "interpretation") return "interpretation";
  if (record.type === "failure_mode") return "failure_mode";
  return "other";
}

async function loadKnowledgeBase() {
  if (knowledgeBaseCache) {
    return knowledgeBaseCache;
  }

  const knowledgeBasePath = path.resolve(
    process.cwd(),
    "../data/knowledge_base/knowledge_base.jsonl"
  );
  const raw = await fs.readFile(knowledgeBasePath, "utf-8");
  knowledgeBaseCache = raw
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => JSON.parse(line) as KnowledgeBaseRecord);
  return knowledgeBaseCache;
}

function scoreRecord(queryTokens: string[], record: KnowledgeBaseRecord) {
  const contentTokens = new Set(tokenize(`${record.category ?? ""} ${record.content}`));
  const overlap = queryTokens.filter((token) => contentTokens.has(token)).length;
  const typeBoost =
    record.type === "interpretation"
      ? 3
      : record.type === "rule"
        ? 2
        : record.type === "definition"
          ? 1
          : record.type === "failure_mode"
            ? 1
            : 0;
  return overlap + typeBoost;
}

function retrieveFallbackDocuments(input: string, records: KnowledgeBaseRecord[]) {
  const queryTokens = tokenize(input);
  const scored = records
    .map((record) => ({ record, score: scoreRecord(queryTokens, record) }))
    .filter((item) => item.score > 0)
    .sort((a, b) => b.score - a.score);

  const selected: KnowledgeBaseRecord[] = [];
  const usedIds = new Set<string>();
  const requiredBuckets = ["definition", "rule", "interpretation"] as const;
  const optionalBuckets = ["failure_mode"] as const;

  for (const bucket of requiredBuckets) {
    const match =
      scored.find((item) => bucketName(item.record) === bucket && !usedIds.has(item.record.id))?.record ??
      records.find((record) => bucketName(record) === bucket && !usedIds.has(record.id));
    if (match) {
      selected.push(match);
      usedIds.add(match.id);
    }
  }

  for (const bucket of optionalBuckets) {
    const match = scored.find(
      (item) => bucketName(item.record) === bucket && !usedIds.has(item.record.id)
    )?.record;
    if (match) {
      selected.push(match);
      usedIds.add(match.id);
    }
  }

  for (const item of scored) {
    if (selected.length >= 6) {
      break;
    }
    if (!usedIds.has(item.record.id)) {
      selected.push(item.record);
      usedIds.add(item.record.id);
    }
  }

  const documents: TraceDocument[] = selected.map((record) => ({
    type: record.type,
    source: record.source,
    content: record.content,
  }));

  const coverage = {
    definition: selected.some((record) => bucketName(record) === "definition"),
    rule: selected.some((record) => bucketName(record) === "rule"),
    interpretation: selected.some((record) => bucketName(record) === "interpretation"),
    failure_mode: selected.some((record) => bucketName(record) === "failure_mode"),
  };

  return {
    documents,
    coverage,
    isSufficient: coverage.definition && coverage.rule && coverage.interpretation,
  };
}

function extractNumber(input: string, pattern: RegExp) {
  const match = input.match(pattern);
  if (!match) {
    return undefined;
  }
  const value = Number.parseFloat(match[1]);
  return Number.isFinite(value) ? value : undefined;
}

function parseBiasSignal(input: string) {
  const male =
    extractNumber(input, /male[^0-9]{0,20}([01](?:\.\d+)?)/i) ??
    extractNumber(input, /men[^0-9]{0,20}([01](?:\.\d+)?)/i) ??
    DATASET_BASELINE.male;
  const female =
    extractNumber(input, /female[^0-9]{0,20}([01](?:\.\d+)?)/i) ??
    extractNumber(input, /women[^0-9]{0,20}([01](?:\.\d+)?)/i) ??
    DATASET_BASELINE.female;
  const difference = Math.abs(male - female);

  let biasStrength = "none";
  if (difference > 0.1) {
    biasStrength = "strong";
  } else if (difference > 0.02) {
    biasStrength = "weak";
  }

  return {
    male,
    female,
    difference,
    biasDetected: difference > 0.1,
    biasStrength,
  };
}

function explainBiasStrength(biasStrength: string) {
  if (biasStrength === "strong") {
    return "The numeric disparity is large enough to count as a strong bias signal.";
  }
  if (biasStrength === "weak") {
    return "The disparity is real but weak, so the system should explain cautiously rather than overclaim.";
  }
  return "The numeric disparity does not show strong evidence of bias on its own.";
}

function buildFallbackExplanation(
  input: string,
  reason: string,
  biasSignal: ReturnType<typeof parseBiasSignal>,
  documents: TraceDocument[]
) {
  void reason;
  void input;
  const sourceSummary =
    documents.length > 0
      ? documents
          .slice(0, 3)
          .map((document) => `${document.type} from ${document.source}`)
          .join(", ")
      : "no retrieved support documents";

  return [
    `Male selection rate is ${biasSignal.male.toFixed(2)}, female selection rate is ${biasSignal.female.toFixed(2)}, and the difference is ${biasSignal.difference.toFixed(2)}.`,
    `Regarding the query "${input}":`,
    explainBiasStrength(biasSignal.biasStrength),
    documents.length > 0
      ? `Retrieved support includes ${sourceSummary}.`
      : "Retrieved support was limited, so this output relies mainly on deterministic bias analysis.",
    "Confidence is reduced because the full multi-agent verification path did not complete.",
  ].join(" ");
}

function buildFallbackPayload(
  input: string,
  reason: string,
  documents: TraceDocument[],
  coverage: Record<string, boolean>,
  biasSignal: ReturnType<typeof parseBiasSignal>
) {
  const explanation = buildFallbackExplanation(input, reason, biasSignal, documents);
  const claims = explanation
    .split(/(?<=[.!?])\s+/)
    .map((part) => part.trim())
    .filter(Boolean)
    .slice(0, 4);
  const supported = claims.map((_, index) => index < Math.max(1, Math.min(documents.length, 3)));
  const confidence = documents.length > 0 ? (biasSignal.biasStrength === "strong" ? 0.46 : 0.38) : 0.24;

  const candidateWarnings = [
    "LLM roundtable skipped because the backend did not produce a timely response.",
  ];

  return {
    explanation,
    confidence,
    bias_detected: biasSignal.biasDetected,
    evidence_used: [
      ...documents.map((document) => ({ content: document.content })),
      {
        content: `Bias summary: male selection rate ${biasSignal.male.toFixed(2)}, female selection rate ${biasSignal.female.toFixed(2)}, difference ${biasSignal.difference.toFixed(2)}.`,
      },
    ],
    warnings: [
      `Transparency fallback mode: ${reason}`,
      "The full multi-agent generation pipeline did not complete.",
    ],
    trace: {
      rounds: 0,
      agents_used: ["bias", "rag", "transparency_fallback"],
      llm: [
        {
          context: "proxy_fallback",
          mode: "json",
          status: "fallback",
          provider: "proxy",
          reason,
          latency_ms: 0,
        },
      ],
      bias: {
        male_rate: biasSignal.male,
        female_rate: biasSignal.female,
        difference: biasSignal.difference,
        bias_strength: biasSignal.biasStrength,
      },
      rag: {
        used_k: documents.length,
        retried: false,
        is_sufficient: coverage.definition && coverage.rule && coverage.interpretation,
        coverage,
        documents,
      },
      roundtable: {
        candidate_count: 1,
        selected_candidate_id: 1,
        reject_votes: 0,
        candidates: [
          {
            candidate_id: 1,
            rank: 1,
            score: confidence,
            confidence,
            text: explanation,
            warnings: candidateWarnings,
          },
        ],
      },
      halluguard: {
        confidence: documents.length > 0 ? 0.58 : 0.29,
        claims,
        supported,
        warning: "Generated by proxy transparency fallback because the backend timed out or failed.",
      },
      thinkbrake: {
        action: documents.length > 0 ? "warn" : "reject",
        reason: "transparency_fallback_mode",
      },
    },
  };
}

async function buildProxyFallback(input: string, reason: string) {
  const records = await loadKnowledgeBase();
  const { documents, coverage } = retrieveFallbackDocuments(input, records);
  const biasSignal = parseBiasSignal(input);
  return buildFallbackPayload(input, reason, documents, coverage, biasSignal);
}

async function parseBackendError(response: Response) {
  let errorPayload: unknown = null;

  try {
    errorPayload = await response.json();
  } catch {
    errorPayload = await response.text();
  }

  if (
    typeof errorPayload === "object" &&
    errorPayload !== null &&
    "detail" in errorPayload
  ) {
    return String(errorPayload.detail);
  }

  if (
    typeof errorPayload === "object" &&
    errorPayload !== null &&
    "error" in errorPayload
  ) {
    return String(errorPayload.error);
  }

  if (typeof errorPayload === "string" && errorPayload.trim().length > 0) {
    return errorPayload;
  }

  return "Backend analyze endpoint failed. Verify backend is running on http://localhost:8000.";
}

function isDegradedPayload(payload: any) {
  const warnings = Array.isArray(payload?.warnings)
    ? payload.warnings.map((warning: unknown) => String(warning).toLowerCase())
    : [];
  const warningSignals = warnings.some(
    (warning: string) =>
      warning.includes("fallback") || warning.includes("did not complete") || warning.includes("timed out")
  );
  const thinkbrakeReason = String(payload?.trace?.thinkbrake?.reason ?? "").toLowerCase();
  const reasonSignal = thinkbrakeReason.includes("fallback") || thinkbrakeReason.includes("timeout");
  const llmSignal = Array.isArray(payload?.trace?.llm)
    ? payload.trace.llm.some((event: any) => String(event?.status ?? "").toLowerCase() === "fallback")
    : false;
  return warningSignals || reasonSignal || llmSignal;
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const input =
      typeof body?.input === "string" && body.input.trim().length > 0
        ? body.input.trim()
        : "";

    if (!input) {
      return NextResponse.json(
        { error: "Input is required.", detail: "Input is required." },
        { status: 400 }
      );
    }

    try {
      const backendResponse = await fetch(BACKEND_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ input }),
        cache: "no-store",
      });

      if (backendResponse.ok) {
        const data = await backendResponse.json();
        const degraded = isDegradedPayload(data);
        return NextResponse.json(
          {
            ...data,
            degraded,
            mode: degraded ? "degraded" : "ok",
            is_cached: false,
          },
          { status: degraded ? 206 : 200 }
        );
      }

      const errorMessage = await parseBackendError(backendResponse);
      if (backendResponse.status >= 500) {
        const fallback = await buildProxyFallback(input, errorMessage);
        return NextResponse.json(
          {
            ...fallback,
            degraded: true,
            mode: "degraded",
          },
          { status: 206 }
        );
      }

      return NextResponse.json(
        {
          error: errorMessage,
          detail: errorMessage,
        },
        { status: backendResponse.status }
      );
    } catch (backendError) {
      // Backend is NOT RUNNING — surface this clearly, do NOT silently fallback
      const message =
        backendError instanceof Error
          ? backendError.message
          : "Unexpected backend proxy failure";

      console.error(`[PROXY] Backend unreachable: ${message}`);

      return NextResponse.json(
        {
          error: `Backend server is not reachable. Please ensure the backend is running on ${BACKEND_URL}. Error: ${message}`,
          detail: `Backend unreachable: ${message}`,
        },
        { status: 503 }
      );
    }
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Unexpected proxy error";
    return NextResponse.json(
      {
        error: `Proxy request failed: ${message}.`,
      },
      { status: 500 }
    );
  }
}
