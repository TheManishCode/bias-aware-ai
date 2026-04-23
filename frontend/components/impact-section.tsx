"use client";

import { motion } from "framer-motion";
import { BarChart3, Shield, Sparkles } from "lucide-react";

import { SectionShell } from "@/components/section-shell";
import { impactStats } from "@/lib/content";

const icons = [Shield, Sparkles, BarChart3];

export function ImpactSection() {
  return (
    <SectionShell
      id="impact"
      eyebrow="Impact"
      title="BRAVE-AI makes advanced AI auditable enough for real deployment."
      lead="Reliable AI is not just an ethics message. It is a product unlock: more adoption, better governance, and a clearer path to high-stakes deployment."
    >
      <div className="grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
        <div className="grid gap-5 md:grid-cols-3">
          {impactStats.map((stat, index) => {
            const Icon = icons[index];
            return (
              <div key={stat.label} className="panel rounded-[30px] p-6">
                <Icon className="h-5 w-5 text-aurora-cyan" />
                <p className="mt-5 text-xs uppercase tracking-[0.28em] text-slate">{stat.label}</p>
                <p className="mt-3 text-2xl font-semibold text-white">{stat.value}</p>
                <p className="mt-3 text-sm leading-7 text-slate">{stat.note}</p>
              </div>
            );
          })}
        </div>
        <div className="panel rounded-[32px] p-7">
          <p className="text-xs uppercase tracking-[0.28em] text-slate">Adoption logic</p>
          <div className="mt-8 space-y-5">
            {[
              { title: "Trust", width: "92%" },
              { title: "Governance readiness", width: "86%" },
              { title: "Deployment confidence", width: "89%" },
            ].map((bar, index) => (
              <div key={bar.title}>
                <div className="flex items-center justify-between text-sm text-white/90">
                  <span>{bar.title}</span>
                  <span>{bar.width}</span>
                </div>
                <div className="mt-3 h-3 overflow-hidden rounded-full bg-white/8">
                  <motion.div
                    initial={{ width: 0 }}
                    whileInView={{ width: bar.width }}
                    viewport={{ once: true }}
                    transition={{ duration: 0.9, delay: index * 0.08 }}
                    className="h-full rounded-full bg-gradient-to-r from-aurora-cyan to-aurora-purple"
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </SectionShell>
  );
}
