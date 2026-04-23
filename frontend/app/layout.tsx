import type { Metadata } from "next";
import { Manrope, Space_Grotesk } from "next/font/google";

import "./globals.css";

const bodyFont = Manrope({
  subsets: ["latin"],
  variable: "--font-body",
});

const displayFont = Space_Grotesk({
  subsets: ["latin"],
  variable: "--font-display",
});

export const metadata: Metadata = {
  title: "BRAVE-AI: Bias-Aware Verifiable Explanations",
  description:
    "Conference-style BRAVE-AI interface for bias detection, grounded reasoning, multi-agent verification, and reliable explanations.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body
        className={`${bodyFont.variable} ${displayFont.variable} bg-black font-[var(--font-body)] text-white antialiased`}
      >
        {children}
      </body>
    </html>
  );
}
