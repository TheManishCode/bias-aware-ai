"use client";

import { motion } from "framer-motion";
import { AlertOctagon, PauseCircle, ScanSearch, TriangleAlert } from "lucide-react";

import { SectionShell } from "@/components/section-shell";
import { failureModes } from "@/lib/content";

const icons = [AlertOctagon, TriangleAlert, ScanSearch, PauseCircle];

export function FailureSection() {
  return (
    <SectionShell
      id="failure"
      eyebrow="Why Current Systems Fail"
      title="Most AI stacks optimize for speed and polish, not trust."
      lead="Traditional LLM products treat explanation as a UI flourish. They lack uncertainty awareness, fairness validation, and any real checkpoint before output becomes action."
    >
      <div className="grid gap-5 lg:grid-cols-2">
        {failureModes.map((item, index) => {
          const Icon = icons[index];
          return (
            <motion.div
              key={item}
              initial={{ opacity: 0, x: index % 2 === 0 ? -24 : 24 }}
              whileInView={{ opacity: 1, x: 0 }}
              viewport={{ once: true }}
              transition={{ duration: 0.55, delay: index * 0.07 }}
              className="panel flex gap-5 rounded-[28px] p-6"
            >
              <div className="rounded-2xl border border-white/8 bg-white/[0.04] p-3">
                <Icon className="h-5 w-5 text-aurora-amber" />
              </div>
              <p className="text-base leading-8 text-white/88">{item}</p>
            </motion.div>
          );
        })}
      </div>
    </SectionShell>
  );
}
