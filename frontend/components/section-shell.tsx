"use client";

import { motion } from "framer-motion";

type SectionShellProps = {
  id: string;
  eyebrow: string;
  title: string;
  lead: string;
  children: React.ReactNode;
  className?: string;
};

export function SectionShell({
  id,
  eyebrow,
  title,
  lead,
  children,
  className = "",
}: SectionShellProps) {
  return (
    <motion.section
      id={id}
      initial={{ opacity: 0, y: 36 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.18 }}
      transition={{ duration: 0.7, ease: "easeOut" }}
      className={`relative mx-auto max-w-7xl scroll-mt-20 px-6 py-24 md:px-10 ${className}`}
    >
      <div className="mb-12 max-w-3xl">
        <span className="pill inline-flex rounded-full px-4 py-1 text-xs uppercase tracking-[0.28em] text-slate">
          {eyebrow}
        </span>
        <h2 className="mt-5 font-[var(--font-display)] text-4xl font-semibold leading-tight text-white md:text-5xl">
          {title}
        </h2>
        <p className="mt-4 max-w-2xl text-base leading-8 text-slate md:text-lg">
          {lead}
        </p>
      </div>
      {children}
    </motion.section>
  );
}
