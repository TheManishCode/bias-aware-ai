"use client";

import { motion } from "framer-motion";
import { ArrowUpRight, Bot, FileLock2, Radar } from "lucide-react";

import { SectionShell } from "@/components/section-shell";
import { futureRoadmap } from "@/lib/content";

const icons = [Bot, FileLock2, Radar];

export function FutureSection() {
  return (
    <SectionShell
      id="future"
      eyebrow="Future Work"
      title="What comes after BRAVE-AI."
      lead="The roadmap focuses on adaptive retrieval, policy-aware auditing, and continuous validation so the framework can move from paper demo into ongoing operations."
    >
      <div className="grid gap-6 lg:grid-cols-3">
        {futureRoadmap.map((item, index) => {
          const Icon = icons[index];
          return (
            <motion.div
              key={item}
              whileHover={{ y: -6 }}
              className="panel rounded-[30px] p-6"
            >
              <div className="flex items-center justify-between">
                <Icon className="h-5 w-5 text-aurora-cyan" />
                <ArrowUpRight className="h-4 w-4 text-white/30" />
              </div>
              <p className="mt-5 text-lg font-semibold text-white">{item}</p>
            </motion.div>
          );
        })}
      </div>
    </SectionShell>
  );
}
