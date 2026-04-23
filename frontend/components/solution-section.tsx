"use client";

import { motion } from "framer-motion";
import { BadgeCheck, Orbit, Radar, Shield } from "lucide-react";

import { SectionShell } from "@/components/section-shell";
import { solutionModules } from "@/lib/content";

const icons = [Orbit, Radar, Shield, BadgeCheck];

export function SolutionSection() {
  return (
    <SectionShell
      id="solution"
      eyebrow="Methodology"
      title="BRAVE-AI integrates bias detection, GRC, HalluGuard, and ThinkBrake in one pipeline."
      lead="Rather than bolting governance on after the fact, the system embeds fairness analysis, structured reasoning, claim-level verification, and control directly into the generation path."
    >
      <div className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <div className="grid gap-5 md:grid-cols-2">
          {solutionModules.map((module, index) => {
            const Icon = icons[index];
            return (
              <motion.div
                key={module.name}
                whileHover={{ y: -6 }}
                className="panel overflow-hidden rounded-[30px] p-6"
              >
                <div
                  className={`absolute inset-x-0 top-0 h-24 bg-gradient-to-br ${module.accent} opacity-55 blur-2xl`}
                />
                <div className="relative">
                  <div className="inline-flex rounded-2xl border border-white/8 bg-white/[0.04] p-3">
                    <Icon className="h-5 w-5 text-aurora-cyan" />
                  </div>
                  <p className="mt-5 text-2xl font-semibold text-white">{module.name}</p>
                  <p className="mt-4 text-sm leading-7 text-slate">{module.summary}</p>
                </div>
              </motion.div>
            );
          })}
        </div>
        <div className="panel rounded-[32px] p-7">
          <p className="text-xs uppercase tracking-[0.28em] text-slate">Animated flow logic</p>
          <div className="mt-8 flex flex-col gap-4">
            {[
              "Bias signal enters first, before explanation begins.",
              "GRC drafts grounded reasoning candidates from typed evidence.",
              "HalluGuard tests support before ThinkBrake approves or refuses.",
            ].map((line, index) => (
              <motion.div
                key={line}
                initial={{ opacity: 0, x: 20 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.5, delay: index * 0.09 }}
                className="rounded-3xl border border-white/8 bg-white/[0.03] p-5"
              >
                <span className="text-xs uppercase tracking-[0.28em] text-slate">
                  Sequence 0{index + 1}
                </span>
                <p className="mt-3 text-base leading-8 text-white/88">{line}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </div>
    </SectionShell>
  );
}
