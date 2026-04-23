"use client";

import { motion } from "framer-motion";
import { AlertTriangle, BrainCircuit, ShieldAlert } from "lucide-react";

import { SectionShell } from "@/components/section-shell";
import { problemCards } from "@/lib/content";

const icons = [ShieldAlert, BrainCircuit, AlertTriangle];

export function ProblemSection() {
  return (
    <SectionShell
      id="problem"
      eyebrow="Problem"
      title="AI is powerful, persuasive, and dangerously overconfident."
      lead="Critical AI products still break in predictable ways: they hallucinate, inherit unfair patterns, and hide uncertainty behind fluent language."
    >
      <div className="grid gap-6 lg:grid-cols-3">
        {problemCards.map((card, index) => {
          const Icon = icons[index];
          return (
            <motion.div
              key={card.id}
              whileHover={{ y: -6, scale: 1.01 }}
              transition={{ duration: 0.25 }}
              className="panel rounded-[30px] p-7"
            >
              <div className="flex items-start justify-between gap-4">
                <div className="rounded-2xl border border-white/8 bg-white/[0.04] p-3">
                  <Icon className="h-5 w-5 text-aurora-cyan" />
                </div>
                <p className="text-right text-3xl font-semibold text-white">{card.metric}</p>
              </div>
              <p className="mt-6 text-xs uppercase tracking-[0.28em] text-slate">
                {card.eyebrow}
              </p>
              <p className="mt-3 text-2xl font-semibold text-white">{card.title}</p>
              <p className="mt-4 text-sm leading-7 text-slate">{card.description}</p>
            </motion.div>
          );
        })}
      </div>

      <div className="mt-10 grid gap-4 md:grid-cols-3">
        {[
          { label: "Hallucinated claims in critical domains", value: 68 },
          { label: "Fairness drift hidden from operators", value: 81 },
          { label: "Teams without calibrated refusal behavior", value: 90 },
        ].map((stat) => (
          <div key={stat.label} className="panel rounded-3xl p-5">
            <p className="text-sm leading-7 text-slate">{stat.label}</p>
            <div className="mt-5 h-2 overflow-hidden rounded-full bg-white/8">
              <motion.div
                initial={{ width: 0 }}
                whileInView={{ width: `${stat.value}%` }}
                viewport={{ once: true }}
                transition={{ duration: 1.1, ease: "easeOut" }}
                className="h-full rounded-full bg-gradient-to-r from-aurora-cyan to-aurora-purple"
              />
            </div>
            <p className="mt-3 text-xl font-semibold text-white">{stat.value}%</p>
          </div>
        ))}
      </div>
    </SectionShell>
  );
}
