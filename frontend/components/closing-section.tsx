"use client";

import { motion } from "framer-motion";
import { ArrowRight, Github, Mail } from "lucide-react";

export function ClosingSection() {
  return (
    <section id="closing" className="mx-auto max-w-7xl px-6 pb-24 pt-8 md:px-10">
      <motion.div
        initial={{ opacity: 0, y: 36 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.2 }}
        transition={{ duration: 0.65 }}
        className="panel rounded-[36px] p-8 md:p-12"
      >
        <p className="text-xs uppercase tracking-[0.28em] text-slate">Closing</p>
        <h2 className="mt-5 max-w-4xl font-[var(--font-display)] text-4xl font-semibold leading-tight text-white md:text-6xl">
          We are not building smarter AI.
          <span className="text-gradient"> We are building safer AI.</span>
        </h2>
        <p className="mt-6 max-w-3xl text-base leading-8 text-slate md:text-lg">
          This frontend is designed to feel like a premium product demo, a founder pitch, and a
          technical research presentation at the same time. It makes the architecture visible, the
          safeguards legible, and the product vision investable.
        </p>
        <div className="mt-10 flex flex-wrap gap-4">
          <a
            href="https://github.com"
            className="btn-primary px-6 py-3 text-sm font-semibold transition hover:scale-[1.02]"
          >
            <Github className="h-4 w-4" />
            GitHub
          </a>
          <a
            href="#simulation"
            className="btn-secondary px-6 py-3 text-sm font-medium transition hover:border-aurora-amber/30 hover:bg-aurora-rose/12"
          >
            Live Demo
            <ArrowRight className="h-4 w-4" />
          </a>
          <a
            href="mailto:team@biasaware.ai"
            className="btn-secondary px-6 py-3 text-sm font-medium transition hover:border-aurora-amber/30 hover:bg-aurora-rose/12"
          >
            <Mail className="h-4 w-4" />
            Contact
          </a>
        </div>
      </motion.div>
    </section>
  );
}
