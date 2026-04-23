"use client";

import { useMemo, useState } from "react";

import { AnimatePresence, motion } from "framer-motion";
import { DatabaseZap, FileSearch2, Gauge, ShieldHalf, Sparkles, Zap } from "lucide-react";

import { SectionShell } from "@/components/section-shell";
import { architectureModules } from "@/lib/content";

const iconMap = [Sparkles, Gauge, DatabaseZap, ShieldHalf, Zap, FileSearch2];

export function ArchitectureSection() {
  const [activeId, setActiveId] = useState(architectureModules[2].id);

  const activeModule = useMemo(
    () => architectureModules.find((module) => module.id === activeId) ?? architectureModules[2],
    [activeId],
  );

  return (
    <SectionShell
      id="architecture"
      eyebrow="System Architecture"
      title="Interactive architecture built for human trust, not just model throughput."
      lead="Click any layer to inspect its role inside the safeguard loop. This section acts like a product demo and technical architecture walkthrough at the same time."
    >
      <div className="grid gap-8 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
        <div className="panel min-w-0 rounded-[34px] p-6 md:p-8">
          <div className="flex flex-col gap-4">
            {architectureModules.map((module, index) => {
              const Icon = iconMap[index];
              const active = module.id === activeId;
              return (
                <button
                  key={module.id}
                  type="button"
                  onClick={() => setActiveId(module.id)}
                  className={`group flex items-center gap-5 rounded-[28px] border p-5 text-left transition ${
                    active
                      ? "border-aurora-amber/30 bg-aurora-rose/10 shadow-glow"
                      : "border-white/8 bg-white/[0.03] hover:border-aurora-amber/20 hover:bg-aurora-rose/6"
                  }`}
                >
                  <div className="rounded-2xl border border-white/8 bg-white/[0.04] p-3">
                    <Icon className={`h-5 w-5 ${active ? "text-aurora-cyan" : "text-slate"}`} />
                  </div>
                  <div className="flex-1">
                    <p className="text-xs uppercase tracking-[0.28em] text-slate">{module.kicker}</p>
                    <p className="mt-2 text-xl font-semibold text-white">{module.title}</p>
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        <div className="panel min-h-[540px] min-w-0 rounded-[34px] p-7">
          <AnimatePresence mode="wait">
            <motion.div
              key={activeModule.id}
              initial={{ opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -18 }}
              transition={{ duration: 0.3 }}
            >
              <p className="text-xs uppercase tracking-[0.28em] text-slate">{activeModule.kicker}</p>
              <h3 className="mt-4 font-[var(--font-display)] text-3xl font-semibold text-white">
                {activeModule.title}
              </h3>
              <p className="mt-4 text-base leading-8 text-slate">{activeModule.insight}</p>

              <div className="mt-8 grid gap-4">
                {activeModule.bullets.map((bullet) => (
                  <div
                    key={bullet}
                    className="rounded-3xl border border-white/8 bg-white/[0.03] px-5 py-4 text-sm leading-7 text-white/90"
                  >
                    {bullet}
                  </div>
                ))}
              </div>

              <div className="mt-8 rounded-3xl border border-white/8 bg-gradient-to-br from-white/[0.07] to-transparent p-5">
                <p className="text-xs uppercase tracking-[0.28em] text-slate">Why it matters</p>
                <p className="mt-3 text-base leading-8 text-white/86">
                  Each layer exists to reduce the gap between what the model can say and what the
                  system should safely claim in a real product.
                </p>
              </div>
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </SectionShell>
  );
}
