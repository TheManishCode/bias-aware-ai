"use client";

import { motion } from "framer-motion";
import { BriefcaseBusiness, Building2, HeartPulse, Landmark } from "lucide-react";

import { SectionShell } from "@/components/section-shell";
import { useCases } from "@/lib/content";

const icons = [BriefcaseBusiness, Building2, HeartPulse, Landmark];

export function UseCasesSection() {
  return (
    <SectionShell
      id="use-cases"
      eyebrow="Key Contributions"
      title="The paper contributes grounded reasoning, claim verification, and control."
      lead="BRAVE-AI is designed as a reusable framework: the same core control philosophy can sit under multiple decision products without changing the safety architecture."
    >
      <div className="grid gap-6 lg:grid-cols-2 xl:grid-cols-4">
        {useCases.map((item, index) => {
          const Icon = icons[index];
          return (
            <motion.div
              key={item.title}
              whileHover={{ y: -6 }}
              className="panel rounded-[30px] p-6"
            >
              <div className="rounded-2xl border border-white/8 bg-white/[0.04] p-3">
                <Icon className="h-5 w-5 text-aurora-cyan" />
              </div>
              <p className="mt-5 text-2xl font-semibold text-white">{item.title}</p>
              <p className="mt-4 text-sm leading-7 text-slate">{item.description}</p>
            </motion.div>
          );
        })}
      </div>
    </SectionShell>
  );
}
