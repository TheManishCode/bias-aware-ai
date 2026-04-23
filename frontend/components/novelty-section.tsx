"use client";

import { motion } from "framer-motion";
import { CheckCircle2, XCircle } from "lucide-react";

import { SectionShell } from "@/components/section-shell";
import { noveltyCards } from "@/lib/content";

export function NoveltySection() {
  return (
    <SectionShell
      id="novelty"
      eyebrow="Research Novelty"
      title="BRAVE-AI is not another RAG demo. It is a verifiable multi-agent framework."
      lead="The novelty is not one model trick. It is the combination of grounded reasoning, fairness-aware explanation, claim-level verification, and confidence-based refusal in a single architecture."
    >
      <div className="grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
        <div className="panel rounded-[32px] p-7">
          <div className="grid gap-4">
            {[
              "Traditional AI stacks optimize for fluent output",
              "Bias checks happen after explanation, if at all",
              "Uncertainty is hidden instead of operationalized",
            ].map((item) => (
              <div key={item} className="flex items-start gap-4 rounded-3xl border border-white/8 bg-white/[0.03] p-4">
                <XCircle className="mt-1 h-5 w-5 text-aurora-rose" />
                <p className="text-sm leading-7 text-white/85">{item}</p>
              </div>
            ))}
          </div>
        </div>
        <div className="grid gap-5 md:grid-cols-3">
          {noveltyCards.map((card, index) => (
            <motion.div
              key={card.title}
              initial={{ opacity: 0, y: 24 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ duration: 0.55, delay: index * 0.09 }}
              className="panel rounded-[30px] p-6"
            >
              <CheckCircle2 className="h-5 w-5 text-aurora-cyan" />
              <p className="mt-5 text-2xl font-semibold text-white">{card.title}</p>
              <p className="mt-4 text-sm leading-7 text-slate">{card.description}</p>
            </motion.div>
          ))}
        </div>
      </div>
    </SectionShell>
  );
}
