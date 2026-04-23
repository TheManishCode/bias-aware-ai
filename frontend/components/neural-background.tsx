"use client";

import { motion } from "framer-motion";

const particles = Array.from({ length: 18 }, (_, index) => ({
  id: index,
  left: `${(index % 6) * 18 + 4}%`,
  top: `${Math.floor(index / 6) * 28 + 10}%`,
  duration: 8 + (index % 5),
  delay: index * 0.25,
}));

export function NeuralBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden">
      <div className="absolute inset-0 bg-hero-radial opacity-90" />
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(255,255,255,0.08),transparent_55%)]" />
      {particles.map((particle) => (
        <motion.div
          key={particle.id}
          initial={{ opacity: 0.15, scale: 0.8 }}
          animate={{
            opacity: [0.15, 0.65, 0.15],
            y: [0, -16, 0],
            x: [0, 12, 0],
          }}
          transition={{
            duration: particle.duration,
            delay: particle.delay,
            repeat: Infinity,
            ease: "easeInOut",
          }}
          className="absolute"
          style={{ left: particle.left, top: particle.top }}
        >
          <div className="relative">
            <div className="h-2 w-2 rounded-full bg-aurora-amber shadow-[0_0_30px_rgba(255,179,102,0.6)]" />
            <div className="absolute left-1 top-1 h-16 w-px -rotate-45 bg-gradient-to-b from-aurora-rose/40 to-transparent" />
          </div>
        </motion.div>
      ))}
    </div>
  );
}
