"use client";

import { motion } from "framer-motion";
import { ArrowRight, ShieldCheck, Sparkles, Waypoints } from "lucide-react";

import { NeuralBackground } from "@/components/neural-background";

export function HeroSection() {
  return (
    <section
      id="hero"
      className="relative isolate overflow-hidden px-6 pb-24 pt-8 md:px-10 md:pb-32"
    >
      <div className="absolute inset-0">
        <NeuralBackground />
      </div>
      <div className="relative mx-auto flex min-h-[92vh] max-w-7xl flex-col justify-center gap-12">
        <motion.div
          initial={{ opacity: 0, y: 36 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, ease: "easeOut" }}
          className="max-w-4xl"
        >
          <div className="pill inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs uppercase tracking-[0.32em] text-slate">
            <Sparkles className="h-3.5 w-3.5 text-aurora-cyan" />
            BRAVE-AI research paper
          </div>
          <h1 className="mt-8 font-[var(--font-display)] text-5xl font-semibold leading-[0.96] text-white md:text-7xl">
            BRAVE-AI
            <span className="text-gradient"> for reliable, verifiable explanations</span>
          </h1>
          <p className="mt-6 max-w-2xl text-lg leading-8 text-slate md:text-xl">
            A conference-style research narrative for bias-aware, verifiable multi-agent AI.
            We combine bias detection, grounded reasoning, HalluGuard, and ThinkBrake into a
            single framework for reliable explanations.
          </p>
          <div className="mt-10 flex flex-wrap gap-4">
            <a
              href="#architecture"
              className="btn-primary group px-6 py-3 text-sm font-semibold transition hover:scale-[1.02]"
            >
              Explore System
              <ArrowRight className="h-4 w-4 transition group-hover:translate-x-0.5" />
            </a>
            <a
              href="#simulation"
              className="btn-secondary px-6 py-3 text-sm font-medium transition hover:border-aurora-amber/30 hover:bg-aurora-rose/12"
            >
              Run Demo Simulation
            </a>
          </div>
        </motion.div>

        <div className="grid gap-6 lg:grid-cols-[1.2fr_0.9fr]">
          <motion.div
            initial={{ opacity: 0, y: 32 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.9, delay: 0.15 }}
            className="panel soft-grid rounded-[32px] p-8"
          >
            <div className="flex flex-wrap items-center justify-between gap-6">
              <div>
                <p className="text-xs uppercase tracking-[0.28em] text-slate">
                  Trust loop snapshot
                </p>
                <p className="mt-3 text-2xl font-semibold text-white md:text-3xl">
                  Bias Detection -&gt; GRC -&gt; HalluGuard -&gt; ThinkBrake
                </p>
              </div>
              <div className="flex gap-3">
                <span className="pill rounded-full px-4 py-2 text-xs text-slate">Grounded</span>
                <span className="pill rounded-full px-4 py-2 text-xs text-slate">Verifiable</span>
              </div>
            </div>
            <div className="mt-10 grid gap-4 md:grid-cols-3">
              {[
                { label: "Decision modes", value: "Answer / Warn / Reject" },
                { label: "Validation layers", value: "4 stacked safeguards" },
                { label: "Paper framing", value: "Conference-style draft" },
              ].map((item) => (
                <div
                  key={item.label}
                  className="rounded-3xl border border-white/8 bg-white/[0.03] p-5"
                >
                  <p className="text-xs uppercase tracking-[0.28em] text-slate">{item.label}</p>
                  <p className="mt-3 text-lg font-semibold text-white">{item.value}</p>
                </div>
              ))}
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 32 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.9, delay: 0.25 }}
            className="panel rounded-[32px] p-7"
          >
            <p className="text-xs uppercase tracking-[0.28em] text-slate">Why this matters</p>
            <div className="mt-6 space-y-5">
              {[
                {
                  icon: ShieldCheck,
                  title: "Safety over fluency",
                  body: "A reliable AI system should refuse gracefully when the evidence fails.",
                },
                {
                  icon: Waypoints,
                  title: "Visible reasoning path",
                  body: "Every answer carries architecture, confidence, and a governance-friendly trace.",
                },
              ].map(({ icon: Icon, title, body }) => (
                <div key={title} className="rounded-3xl border border-white/8 bg-white/[0.03] p-5">
                  <Icon className="h-5 w-5 text-aurora-cyan" />
                  <p className="mt-4 text-lg font-semibold text-white">{title}</p>
                  <p className="mt-2 text-sm leading-7 text-slate">{body}</p>
                </div>
              ))}
            </div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
